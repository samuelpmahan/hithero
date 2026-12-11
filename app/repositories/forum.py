"""Forum posts, comments and votes."""
from sqlalchemy import case, delete, desc, select, update
from sqlalchemy.orm import Session

from app.models import ForumComment, ForumPost, PostVote


def list_posts(db: Session) -> list[ForumPost]:
    return db.query(ForumPost).order_by(ForumPost.created_at.desc()).all()


def post_ids(db: Session) -> list[int]:
    return [post_id for (post_id,) in db.query(ForumPost.id).order_by(ForumPost.id)]


def get_post(db: Session, post_id: int) -> ForumPost | None:
    return db.query(ForumPost).filter(ForumPost.id == post_id).first()


def get_comment(db: Session, comment_id: int) -> ForumComment | None:
    return db.query(ForumComment).filter(ForumComment.id == comment_id).first()


def list_comments(db: Session, post_id: int) -> list[ForumComment]:
    return (
        db.query(ForumComment)
        .filter(ForumComment.post_id == post_id)
        .order_by(desc(ForumComment.created_at))
        .all()
    )


def get_vote(db: Session, post_id: int, user_id: int) -> PostVote | None:
    return db.query(PostVote).filter(PostVote.post_id == post_id, PostVote.user_id == user_id).first()


def add(db: Session, item) -> None:
    db.add(item)


def remove(db: Session, item) -> None:
    db.delete(item)


def user_has_activity(db: Session, user_id: int) -> bool:
    """Whether the user wrote a post or comment or voted (the forum tables point at their account)."""
    return any(
        db.query(model.id).filter(model.user_id == user_id).first() is not None
        for model in (ForumPost, ForumComment, PostVote)
    )


def hand_over_activity(db: Session, from_user_id: int, to_user_id: int) -> None:
    """Credit a user's posts and comments to another account and drop their
    votes. Vote totals on posts stay as they are (upvote_count is stored)."""
    db.execute(update(ForumPost).where(ForumPost.user_id == from_user_id).values(user_id=to_user_id))
    db.execute(update(ForumComment).where(ForumComment.user_id == from_user_id).values(user_id=to_user_id))
    db.execute(delete(PostVote).where(PostVote.user_id == from_user_id))


def delete_post_with_children(db: Session, post_id: int) -> None:
    """The models define no ON DELETE CASCADE, so votes and comments go
    first. All of the post's comments go in one statement, which also
    satisfies the reply-to-parent foreign key."""
    db.execute(delete(PostVote).where(PostVote.post_id == post_id))
    db.execute(delete(ForumComment).where(ForumComment.post_id == post_id))
    db.execute(delete(ForumPost).where(ForumPost.id == post_id))


def comment_and_reply_ids(db: Session, comment_id: int) -> list[int]:
    """The comment's id plus every reply beneath it, replies to replies included."""
    ids = [comment_id]
    frontier = [comment_id]
    while frontier:
        frontier = db.execute(
            select(ForumComment.id).where(ForumComment.parent_comment_id.in_(frontier))
        ).scalars().all()
        ids.extend(frontier)
    return ids


def delete_comments(db: Session, post_id: int, ids: list[int]) -> None:
    """Delete the comments and lower the post's comment count by as many (never below 0)."""
    db.execute(delete(ForumComment).where(ForumComment.id.in_(ids)))
    removed = len(ids)
    db.execute(
        update(ForumPost)
        .where(ForumPost.id == post_id)
        .values(comment_count=case((ForumPost.comment_count >= removed, ForumPost.comment_count - removed), else_=0))
    )
