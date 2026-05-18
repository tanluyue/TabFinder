from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from .ui import AppDelegate

app = NSApplication.sharedApplication()
app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
delegate = AppDelegate.alloc().init()
app.setDelegate_(delegate)
app.run()
