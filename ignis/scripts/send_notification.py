import asyncio


def send_notification(summary: str, body: str = None):
    args = ["notify-send", "-a", "Exo", "--", summary]
    if body:
        args.append(body)
    asyncio.create_task(asyncio.create_subprocess_exec(*args))
