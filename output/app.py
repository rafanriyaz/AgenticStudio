tasks = [
    {"id": 1, "task": "Design UI", "status": "Done"},
    {"id": 2, "task": "Setup API", "status": "In Progress"},
    {"id": 3, "task": "Configure Docker", "status": "Pending"}
]
print("--- TASK SUMMARY ---")
for t in tasks:
    print(f"Task {t['id']}: {t['task']} - {t['status']}")