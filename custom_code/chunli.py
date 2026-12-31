import random
import subprocess

from mpf.core.custom_code import CustomCode


class ChunLi(CustomCode):

    TIC_SERIAL = "00506424"

    # ---------------------------------------------------------------
    # MOTION SETTINGS
    # ---------------------------------------------------------------

    # Speed used for the final physical return to the home switch.
    HOME_SPEED = 900000

    # Speed used for the three intro/animation position moves.
    ANIMATION_SPEED = 5000000

    # Motion profile for position moves.
    MAX_SPEED = 5000000
    STARTING_SPEED = 3000000
    MAX_ACCEL = 5000000
    MAX_DECEL = 5000000

    # Full-step mode:
    #
    # 200 steps = 360 degrees
    # 50 steps  = 90 degrees
    # 20 steps  = 36 degrees
    #
    ANIMATION_FORWARD_STEPS = 50
    ANIMATION_REVERSE_STEPS = 20
    ANIMATION_FORWARD_AGAIN_STEPS = 20

    # ---------------------------------------------------------------
    # CHUN-LI FIGHTER MODE RULES
    # ---------------------------------------------------------------

    # Speed lost per spinner spin, and gained back per second.
    SPIN_SPEED_LOSS = 1
    SPEED_REGEN = 1

    # Jackpot = chun_speed x this.
    JACKPOT_PER_SPEED = 1500000

    # She only changes speed at these levels. Going down, she drops to a
    # level when chun_speed reaches it. Going back up, she stays at her
    # current level until chun_speed reaches the next one.
    SPEED_LEVELS = (100, 75, 50, 25, 0)

    # A second ramp exit inside this window is ignored (switch bounce).
    EXIT_LOCKOUT = 1.0

    # Map the current speed level (25-100) to Tic velocity. Level 0 is a stop.
    MIN_DYNAMIC_VELOCITY = 1250000
    MAX_DYNAMIC_VELOCITY = 5000000
    DYNAMIC_SPEED_MIN = 0
    DYNAMIC_SPEED_MAX = 100

    # Tic command timeout is 1 second.
    HEARTBEAT_INTERVAL = 0.20

    # Small delay between position commands.
    MOVE_DELAY = 0.15

    def on_load(self):

        # -----------------------------------------------------------
        # STATE
        # -----------------------------------------------------------

        # Possible states:
        #
        #   idle
        #   starting          (Tic is being reset, homing move not sent yet:
        #                      the home switch is ignored)
        #   homing
        #   moving_50
        #   moving_back_20
        #   moving_forward_20
        #   returning_home
        #   spinning          (fighter mode, motor speed = speed level)
        #   fighter_homing    (fighter mode, speed hit 0: find home,
        #                      then run the animation)
        #
        self.state = "idle"

        # Tracks whether the mechanism is physically known to be home.
        self.at_home = True

        # True only during the chunli_fighter mode.
        self.fighter_active = False
        self.last_velocity = None
        self.last_exit_time = None

        # -----------------------------------------------------------
        # MPF EVENTS
        # -----------------------------------------------------------

        self.machine.events.add_handler(
            "chunli_intro_start",
            self.intro_start
        )

        self.machine.events.add_handler(
            "chunli_home",
            self.home
        )

        self.machine.events.add_handler(
            "chunli_move_90",
            self.move_90
        )

        # global.yaml only passes the home switch on while a ball is in
        # play. Listen to it directly too, so she can still stop at home
        # after a drain. home() ignores the second call.
        self.machine.events.add_handler(
            "s_stepper_home_active",
            self.home
        )

        # Chun-Li fighter mode.
        for event, handler in (
            ("mode_chunli_fighter_started", self._fighter_start),
            ("mode_chunli_fighter_stopped", self._fighter_stop),
            ("s_loop_spinner_active", self._fighter_spin),
            ("s_center_spinner_active", self._fighter_spin),
            ("timer_chunli_fighter_timer_tick", self._fighter_tick),
            ("s_chunli_exit_active", self._fighter_exit),
        ):
            self.machine.events.add_handler(event, handler)

        # -----------------------------------------------------------
        # HEARTBEAT
        # -----------------------------------------------------------

        self.machine.clock.schedule_interval(
            self._heartbeat,
            self.HEARTBEAT_INTERVAL
        )

        self.log.info(
            "ChunLi custom code loaded."
        )

    # ---------------------------------------------------------------
    # TIC COMMAND
    # ---------------------------------------------------------------

    def _ticcmd(self, *args):
        """Send a command to the Pololu Tic."""

        command = [
            "ticcmd",
            "-d",
            self.TIC_SERIAL,
            *args
        ]

        try:

            subprocess.run(
                command,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            return True

        except subprocess.CalledProcessError:

            self.log.warning(
                "Tic command failed: %s",
                " ".join(command)
            )

            return False

    # ---------------------------------------------------------------
    # HEARTBEAT
    # ---------------------------------------------------------------

    def _heartbeat(self):
        """Keep the Tic alive and retry a failed fighter mode velocity."""

        # Preserve the existing Tic heartbeat.
        self._ticcmd("--reset-command-timeout")

        if self.fighter_active and self.state == "spinning":
            self._update_velocity()

    # ---------------------------------------------------------------
    # CHUN-LI FIGHTER MODE
    # ---------------------------------------------------------------
    #
    # Player variables (for slides):
    #
    #   chun_speed              0-100
    #   chun_speed_level        100 / 75 / 50 / 25 / 0 (what the motor does)
    #   chunli_jackpot_value    chun_speed x 1,500,000
    #   chunli_jackpot_awarded  what the last ramp exit paid
    #
    # Events posted (scoring, slides and sounds are in chunli_fighter.yaml):
    #
    #   chunli_fighter_slow     dropped a speed level
    #   chunli_fighter_jackpot  ramp exit hit

    def _fighter_start(self, **kwargs):
        """Full speed."""

        self.fighter_active = True
        self.last_velocity = None
        self.last_exit_time = None

        # Clear any Tic error or safe start left over from before.
        self._ticcmd("--resume")

        self._full_speed()

        self.log.info("ChunLi fighter started.")

    def _fighter_stop(self, **kwargs):
        """Slow down and stop at home."""

        if not self.fighter_active:
            return

        self.fighter_active = False

        # Already home and stopped, or field has already started homing her.
        if self.state in ("idle", "starting", "homing"):
            return

        self.state = "homing"
        self.at_home = False
        self._ticcmd("--velocity", str(self.HOME_SPEED))

        self.log.info("ChunLi fighter stopped. Homing.")

    def _fighter_spin(self, **kwargs):
        """One spin of either spinner slows her down."""

        if self.fighter_active:
            self._change_speed(-self.SPIN_SPEED_LOSS)

    def _fighter_tick(self, **kwargs):
        """She speeds back up every second."""

        if self.fighter_active:
            self._change_speed(self.SPEED_REGEN)

    def _fighter_exit(self, **kwargs):
        """Ramp exit: pay the jackpot and go back to full speed."""

        if not self.fighter_active:
            return

        now = self.machine.clock.get_time()

        if (self.last_exit_time is not None
                and now - self.last_exit_time < self.EXIT_LOCKOUT):
            return

        self.last_exit_time = now

        player = self.machine.game.player
        player.chunli_jackpot_awarded = player.chunli_jackpot_value
        self.machine.events.post("chunli_fighter_jackpot")

        self._full_speed()

    def _full_speed(self):
        """Set chun_speed to 100 and spin at maximum."""

        self._set_speed(100)
        self.machine.game.player.chun_speed_level = 100
        self.state = "spinning"
        self.at_home = False
        self._update_velocity()

    def _set_speed(self, speed):
        """Set chun_speed and the jackpot value that goes with it."""

        player = self.machine.game.player
        player.chun_speed = max(0, min(100, speed))
        player.chunli_jackpot_value = (
            player.chun_speed * self.JACKPOT_PER_SPEED
        )

    def _change_speed(self, change):
        """Change chun_speed and move her between speed levels."""

        player = self.machine.game.player
        self._set_speed(player.chun_speed + change)

        old_level = player.chun_speed_level
        index = self.SPEED_LEVELS.index(old_level)

        # Down: one award for every level reached.
        while (index + 1 < len(self.SPEED_LEVELS)
                and player.chun_speed <= self.SPEED_LEVELS[index + 1]):
            index += 1
            self.machine.events.post("chunli_fighter_slow")

        # Up: only when chun_speed is all the way back to the next level.
        while index > 0 and player.chun_speed >= self.SPEED_LEVELS[index - 1]:
            index -= 1

        level = self.SPEED_LEVELS[index]

        if level == old_level:
            return

        player.chun_speed_level = level
        self.log.info("ChunLi speed level: %d -> %d.", old_level, level)

        if level == 0:
            # She can be facing anywhere, so find home first.
            # home() then starts the animation.
            self.state = "fighter_homing"
            self.last_velocity = None
            self._ticcmd("--velocity", str(self.HOME_SPEED))
            return

        self.state = "spinning"
        self.at_home = False
        self._update_velocity()

    def _update_velocity(self):
        """Send the velocity for the current speed level, if it changed."""

        level = self.machine.game.player.chun_speed_level

        # Linear mapping:
        #  25 -> 2,187,500
        #  50 -> 3,125,000
        #  75 -> 4,062,500
        # 100 -> 5,000,000
        velocity = self.MIN_DYNAMIC_VELOCITY + int(
            (level - self.DYNAMIC_SPEED_MIN)
            * (self.MAX_DYNAMIC_VELOCITY - self.MIN_DYNAMIC_VELOCITY)
            / (self.DYNAMIC_SPEED_MAX - self.DYNAMIC_SPEED_MIN)
        )

        # Avoid sending the same velocity repeatedly.
        if velocity == self.last_velocity:
            return

        if self._ticcmd("--velocity", str(velocity)):
            self.last_velocity = velocity

    # ---------------------------------------------------------------
    # MODE START
    # ---------------------------------------------------------------

    def intro_start(self, **kwargs):
        """
        Reset the Tic and begin automatic homing.
        """

        self.log.info(
            "ChunLi intro starting."
        )

        # Not "homing" yet. After the fighter mode she is still turning, and
        # if she passed home before _start_homing ran, home() marked her as
        # done and the homing move then ran with nothing left to stop it.
        self.state = "starting"
        self.at_home = False

        # Reset the Tic.
        self._ticcmd(
            "--reset"
        )

        # Start homing shortly after reset.
        self.machine.clock.schedule_once(
            self._start_homing,
            0.05
        )

    # ---------------------------------------------------------------
    # START HOMING
    # ---------------------------------------------------------------

    def _start_homing(self):
        """
        Start continuous movement toward the physical home switch.
        """

        # Something else took over the motor (or this is a second call).
        if self.state != "starting":
            return

        self._ticcmd(
            "--max-speed",
            str(self.MAX_SPEED)
        )

        self._ticcmd(
            "--starting-speed",
            str(self.STARTING_SPEED)
        )

        self._ticcmd(
            "--max-accel",
            str(self.MAX_ACCEL)
        )

        self._ticcmd(
            "--max-decel",
            str(self.MAX_DECEL)
        )

        # Exit safe start.
        self._ticcmd(
            "--resume"
        )

        # Initial homing is deliberately slower.
        self._ticcmd(
            "--velocity",
            str(self.HOME_SPEED)
        )

        # From here on the home switch stops her.
        self.state = "homing"

        self.log.info(
            "ChunLi homing motion started at %d.",
            self.HOME_SPEED
        )

    # ---------------------------------------------------------------
    # HOME SWITCH
    # ---------------------------------------------------------------

    def home(self, **kwargs):
        """
        Physical home switch activated.

        Used for both initial homing and the final return
        at the end of the entrance animation.
        """

        # -----------------------------------------------------------
        # FIGHTER MODE: SPEED HIT 0
        # -----------------------------------------------------------

        if self.state == "fighter_homing":

            self._ticcmd(
                "--halt-and-set-position",
                "0"
            )

            self.state = "idle"
            self.at_home = True
            self.start_animation()

            return

        # -----------------------------------------------------------
        # INITIAL HOMING
        # -----------------------------------------------------------

        if self.state == "homing":

            self.log.info(
                "ChunLi home switch activated during startup homing."
            )

            self._ticcmd(
                "--halt-and-set-position",
                "0"
            )

            self.state = "idle"
            self.at_home = True

            self.log.info(
                "ChunLi homed. Position = 0."
            )

            return

        # -----------------------------------------------------------
        # RETURNING HOME
        # -----------------------------------------------------------

        if self.state == "returning_home":

            self.log.info(
                "ChunLi home switch activated during animation."
            )

            self._ticcmd(
                "--halt-and-set-position",
                "0"
            )

            self.state = "idle"
            self.at_home = True

            self.log.info(
                "ChunLi returned home. Position reset to 0."
            )

            return

    # ---------------------------------------------------------------
    # ENTRANCE SWITCH
    # ---------------------------------------------------------------

    def move_90(self, **kwargs):
        """
        Entrance switch behavior.

        Every other trigger is ignored.

        Active trigger runs:

            +50 steps
            -20 steps
            +20 steps
            continuous reverse until home switch
        """

        # The fighter mode controls the motor itself.
        if self.fighter_active:
            return

        # -----------------------------------------------------------
        # IGNORE DURING HOMING
        # -----------------------------------------------------------

        if self.state == "homing":
            return

        # -----------------------------------------------------------
        # IGNORE TRIGGERS WHILE ANIMATION IS RUNNING
        # -----------------------------------------------------------

        if self.state != "idle":
            return

        # -----------------------------------------------------------
        # RANDOMLY RUN THE ANIMATION OR IGNORE THIS TRIGGER
        # -----------------------------------------------------------

        # Each entrance trigger gets an independent 50/50 decision;
        # unlike the previous toggle, this can randomly select the
        # animation on consecutive triggers or skip several in a row.
        if random.choice((True, False)):

            self.log.info(
                "ChunLi entrance trigger: randomly selected; starting animation."
            )

            self.start_animation()

        else:

            self.log.info(
                "ChunLi entrance trigger: randomly selected; animation skipped."
            )

    # ---------------------------------------------------------------
    # START ANIMATION
    # ---------------------------------------------------------------

    def start_animation(self):
        """
        Start:

            +50 steps
        """

        if self.state != "idle":
            return

        self.state = "moving_50"
        self.at_home = False

        success = self._ticcmd(
            "--position-relative",
            str(self.ANIMATION_FORWARD_STEPS)
        )

        if not success:

            self.state = "idle"

            self.log.warning(
                "ChunLi +50 movement failed."
            )

            return

        self.log.info(
            "ChunLi animation: +50 steps."
        )

        # Tell MPF that the ChunLi animation actually started.
        self.machine.events.post("chunli_animation_started")

        # Give the Tic time to complete the move.
        self.machine.clock.schedule_once(
            self._animation_reverse_20,
            self.MOVE_DELAY
        )

    # ---------------------------------------------------------------
    # ANIMATION: REVERSE 20
    # ---------------------------------------------------------------

    def _animation_reverse_20(self):
        """
        Move:

            -20 steps
        """

        if self.state != "moving_50":
            return

        self.state = "moving_back_20"

        success = self._ticcmd(
            "--position-relative",
            str(-self.ANIMATION_REVERSE_STEPS)
        )

        if not success:

            self.state = "idle"

            self.log.warning(
                "ChunLi animation -20 movement failed."
            )

            return

        self.log.info(
            "ChunLi animation: -20 steps."
        )

        self.machine.clock.schedule_once(
            self._animation_forward_20,
            self.MOVE_DELAY
        )

    # ---------------------------------------------------------------
    # ANIMATION: FORWARD 20
    # ---------------------------------------------------------------

    def _animation_forward_20(self):
        """
        Move:

            +20 steps
        """

        if self.state != "moving_back_20":
            return

        self.state = "moving_forward_20"

        success = self._ticcmd(
            "--position-relative",
            str(self.ANIMATION_FORWARD_AGAIN_STEPS)
        )

        if not success:

            self.state = "idle"

            self.log.warning(
                "ChunLi animation +20 movement failed."
            )

            return

        self.log.info(
            "ChunLi animation: +20 steps."
        )

        # After the +20 finishes, begin the slow continuous
        # return toward the physical home switch.
        self.machine.clock.schedule_once(
            self._start_animation_return,
            self.MOVE_DELAY
        )

    # ---------------------------------------------------------------
    # ANIMATION: RETURN HOME
    # ---------------------------------------------------------------

    def _start_animation_return(self):
        """
        Continuously move backward at 900,000 until the physical
        home switch activates.
        """

        if self.state != "moving_forward_20":
            return

        self.state = "returning_home"

        success = self._ticcmd(
            "--velocity",
            str(-self.HOME_SPEED)
        )

        if not success:

            self.state = "idle"

            self.log.warning(
                "ChunLi animation return-home command failed."
            )

            return

        self.log.info(
            "ChunLi animation: returning home at %d.",
            self.HOME_SPEED
        )
