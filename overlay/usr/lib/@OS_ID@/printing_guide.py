"""Fixed navigation and local-only print readiness for the Center."""
import shutil
from device_doctor import print_service_state

OS_ID = "@OS_ID@"
TASKS = (
    ("add", "Add a printer", "Turn the printer on. Connect it directly by USB or to the same trusted network. In Printers, choose Add and prefer driverless IPP when supported. Print a test page yourself after setup.", ("systemsettings", "kcm_printer_manager"), "Open printer settings"),
    ("queue", "Review print jobs", "Open your printer in Printers to review its queue. If pages are waiting, check paper, ink, the cover and the connection before resuming or cancelling your own jobs. Paksa will not cancel or print anything here.", ("systemsettings", "kcm_printer_manager"), "Open printer settings"),
    ("scan", "Scan a document", "Open Skanlite, choose your scanner, preview a page and check the result before saving. Connecting by USB or a trusted local network may help. Choose a private folder for sensitive documents.", ("skanlite",), "Open scanning app"),
    ("pdf", "Work with scanned PDFs", "Open Paksa PDF tools to combine pages, make existing scans searchable or review other PDF options. Choose only the files you want to process and check the saved result.", (f"{OS_ID}-pdf",), "Open PDF tools"),
    ("repair", "Troubleshoot a printer or scanner", "Device Doctor can check CUPS, print queues and USB/network scanner discovery. Discovery may contact devices on the local network. Repairs require your approval.", (f"{OS_ID}-jobs", "--page", "Device Doctor"), "Open Device Doctor"),
    ("network", "Review network connection", "For network printers and scanners, check whether your computer is connected to a trusted network. Do not disable the firewall or bypass company policy.", "connectivity-guide", "Open connectivity center"),
)


def task_for(key):
    return next((row for row in TASKS if row[0] == key), None)


def available_action(key, which=shutil.which):
    row = task_for(key)
    if row is None:
        return None
    action = row[3]
    return action if isinstance(action, str) or which(action[0]) else None


def readiness_report():
    """Check only local system service and launcher presence; not device availability."""
    raw = print_service_state()
    state = {"active": "Active", "inactive": "Inactive", "failed": "Failed",
             "activating": "Starting", "deactivating": "Stopping"}.get(raw, "Unknown")
    def launcher(name):
        return "Found" if shutil.which(name) else "Not found"
    return "\n".join((
        "Local print service: " + state,
        "Printer settings launcher: " + launcher("systemsettings"),
        "Scanning app launcher: " + launcher("skanlite"),
        "PDF tools launcher: " + launcher(f"{OS_ID}-pdf"),
        "Device Doctor launcher: " + launcher(f"{OS_ID}-jobs"),
        "Printer, queue and scanner readiness: Not tested",
    ))
