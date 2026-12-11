"""Forum routes: posts, comments, voting, editing, and moderation.

The rules (HTML cleaning, vote counting, who may edit what) live in
services/forum.py; the queries in repositories/forum.py.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, Form, Path, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH, CurrentUser, require_admin, require_login
from app.limiter import limiter
from app.repositories import forum as forum_repo
from app.schemas import CommentEdit, CommentIn, CommentOut, CreatePostRequest, PostDisplay, PostUpdate, VoteInput
from app.services import forum
from app.utils import model_to_dict

router = APIRouter()

@router.post("/forum/create_post", dependencies=[OLD_PATH])
@limiter.limit("5/minute")
def create_post(request: Request, title: str = Form(...), content: str = Form(...), user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    return forum.create_post(db, user.id, title, content)

@router.get("/forum/get_posts", dependencies=[OLD_PATH])
def get_posts(db: Session = Depends(get_db)):
    """All forum posts, newest first."""
    return forum_repo.list_posts(db)

@router.get("/forum/get_post", dependencies=[OLD_PATH])
def get_post(post_id: int, db: Session = Depends(get_db)):
    """One post by its ID; 404 if there is none."""
    return forum.get_post(db, post_id)

@router.post("/forum/posts/{post_id}/vote", dependencies=[OLD_PATH])
def handle_post_vote(post_id: int, vote_data: VoteInput, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    forum.check_vote_type(vote_data.vote_type)
    post = forum.get_post(db, post_id)
    return forum.vote(db, post, user.id, vote_data.vote_type)

@router.post("/forum/posts/{post_id}/comment", dependencies=[OLD_PATH], summary="Add a new comment to a specific post")
@limiter.limit("5/minute")
def add_comment_to_post(request: Request, post_id: int, content: str = Form(...), parent_comment_id: Optional[int] = Form(None), user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    post = forum.get_post(db, post_id)
    forum.check_parent_comment(db, parent_comment_id)
    return forum.add_comment(db, post, user.id, content, parent_comment_id)

@router.get("/forum/comments/{post_id}/", dependencies=[OLD_PATH])
def get_comments_for_post(post_id: int = Path(..., gt=0), db: Session = Depends(get_db)) -> List[dict]:
    """A post's comments, newest first."""
    forum.get_post(db, post_id)
    return [model_to_dict(comment) for comment in forum_repo.list_comments(db, post_id)]

@router.delete("/forum/post/{post_id}/delete", dependencies=[OLD_PATH])
def delete_post(post_id: int, user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Admins only."""
    forum.delete_post(db, post_id)
    return

@router.delete("/forum/comment/{comment_id}/delete", dependencies=[OLD_PATH])
def delete_comment(comment_id: int, user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Admins only. To let authors delete their own comments, switch the
    dependency to require_login and check comment.user_id == user.id in the service."""
    forum.delete_comment(db, comment_id)
    return {"detail": f"Comment ID {comment_id} successfully deleted."}

@router.patch("/forum/post/{post_id}/update", dependencies=[OLD_PATH])
def update_post(post_id: int, post_data: PostUpdate, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    """Only the post's author may edit it."""
    return forum.edit_post(db, post_id, user.id, post_data.title, post_data.content)

@router.patch("/forum/comment/{comment_id}/update", dependencies=[OLD_PATH])
def update_comment(comment_id: int, content: str = Form(...), user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    """Only the comment's author may edit it."""
    return forum.edit_comment(db, comment_id, user.id, content)


# --- /api/v1 (S-1) ---------------------------------------------------------------

@router.get("/api/v1/forum/posts", response_model=list[PostDisplay])
def v1_list_posts(db: Session = Depends(get_db)):
    return forum_repo.list_posts(db)


@router.post("/api/v1/forum/posts", response_model=PostDisplay, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def v1_create_post(request: Request, body: CreatePostRequest, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    return forum.create_post(db, user.id, body.title, body.content)


@router.get("/api/v1/forum/posts/{post_id}", response_model=PostDisplay)
def v1_get_post(post_id: int, db: Session = Depends(get_db)):
    return forum.get_post(db, post_id)


@router.patch("/api/v1/forum/posts/{post_id}", response_model=PostDisplay)
def v1_edit_post(post_id: int, body: PostUpdate, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    """Only the author may edit (403 otherwise)."""
    return forum.edit_post(db, post_id, user.id, body.title, body.content)


@router.delete("/api/v1/forum/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def v1_delete_post(post_id: int, user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    forum.delete_post(db, post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/api/v1/forum/posts/{post_id}/vote", response_model=PostDisplay)
def v1_vote(post_id: int, body: VoteInput, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    """vote_type 1 or -1. The same vote again takes it back."""
    forum.check_vote_type(body.vote_type)
    return forum.vote(db, forum.get_post(db, post_id), user.id, body.vote_type)


@router.get("/api/v1/forum/posts/{post_id}/comments", response_model=list[CommentOut])
def v1_list_comments(post_id: int, db: Session = Depends(get_db)):
    forum.get_post(db, post_id)
    return forum_repo.list_comments(db, post_id)


@router.post("/api/v1/forum/posts/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def v1_add_comment(request: Request, post_id: int, body: CommentIn, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    post = forum.get_post(db, post_id)
    forum.check_parent_comment(db, body.parent_comment_id)
    return forum.add_comment(db, post, user.id, body.content, body.parent_comment_id)


@router.patch("/api/v1/forum/comments/{comment_id}", response_model=CommentOut)
def v1_edit_comment(comment_id: int, body: CommentEdit, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    """Only the author may edit (403 otherwise)."""
    return forum.edit_comment(db, comment_id, user.id, body.content)


@router.delete("/api/v1/forum/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def v1_delete_comment(comment_id: int, user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    forum.delete_comment(db, comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
