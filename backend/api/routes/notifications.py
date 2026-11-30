from fastapi import APIRouter, HTTPException, Query

from backend.database.connection import get_connection

router = APIRouter(tags=["Notifications"])


@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
):
    where_sql = "WHERE is_read = 0" if unread_only else ""
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT id, title, message, category, severity, is_read, created_at
            FROM notifications
            {where_sql}
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        unread_count = connection.execute(
            "SELECT COUNT(*) FROM notifications WHERE is_read = 0"
        ).fetchone()[0]
    return {
        "items": [dict(r) for r in rows],
        "total": len(rows),
        "unread_count": unread_count,
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int):
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM notifications WHERE id = ?",
            (notification_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Notification not found.")
        connection.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ?",
            (notification_id,),
        )
    return {"message": "Notification marked as read.", "id": notification_id}


@router.post("/notifications/read-all")
def mark_all_notifications_read():
    with get_connection() as connection:
        connection.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
    return {"message": "All notifications marked as read."}


@router.delete("/notifications/{notification_id}")
def delete_notification(notification_id: int):
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM notifications WHERE id = ?",
            (notification_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Notification not found.")
        connection.execute("DELETE FROM notifications WHERE id = ?", (notification_id,))
    return {"message": "Notification deleted.", "deleted_id": notification_id}


@router.delete("/notifications")
def clear_all_notifications():
    with get_connection() as connection:
        connection.execute("DELETE FROM notifications")
    return {"message": "All notifications cleared."}
