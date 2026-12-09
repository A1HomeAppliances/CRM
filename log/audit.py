from datetime import datetime, timezone

def record_action(user, action, target,  details):
    event = {
        "user": user,
        "action": action,
        "target": target,
        "details": details,
        "date": datetime.now(timezone.utc)
    }
    print(event)