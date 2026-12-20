"""Service menu on the flippers and the action button.

The coin door service buttons are not wired, so this stands in for them.

- Open the menu: hold the action button for 3 seconds in attract mode
  (never during a game).
- In the menu:
    left flipper   = left  (previous tab, or lower value)
    right flipper  = right (next tab, or higher value)
    action button  = down  (into a tab, or next item)
    start button   = back  (back to the tabs; on the Exit tab it leaves the menu)

MPF's service mode listens for sw_service_enter/esc/down_active, the events
the coin door buttons would post if they were tagged service_enter, etc.
Start needs nothing here: MPF already maps it to "back".
"""

from mpf.core.custom_code import CustomCode

HOLD_MS = 3000

# switch event -> service event, only while the menu is open
MENU_BUTTONS = {
    "s_left_flipper_active": "sw_service_esc_active",
    "s_right_flipper_active": "sw_service_enter_active",
    "s_action_active": "sw_service_down_active",
}


class ServiceButtons(CustomCode):

    def on_load(self):
        self.in_menu = False
        self.machine.switch_controller.add_switch_handler(
            "s_action", self.action_held, state=1, ms=HOLD_MS)
        self.machine.events.add_handler("service_mode_entered", self.menu_opened)
        self.machine.events.add_handler("service_mode_exited", self.menu_closed)
        for switch_event, service_event in MENU_BUTTONS.items():
            self.machine.events.add_handler(
                switch_event, self.menu_button, service_event=service_event)

    def action_held(self, **kwargs):
        if self.in_menu or self.machine.service.is_in_service():
            return
        if self.machine.game or not self.machine.modes["attract"].active:
            return
        self.info_log("Action held %sms in attract: opening service menu", HOLD_MS)
        self.machine.events.post("sw_service_enter_active")

    def menu_opened(self, **kwargs):
        self.in_menu = True

    def menu_closed(self, **kwargs):
        self.in_menu = False

    def menu_button(self, service_event, **kwargs):
        if self.in_menu:
            self.machine.events.post(service_event)
