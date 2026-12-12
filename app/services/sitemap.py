"""S-2: /sitemap.xml, built from the database on each request so every
teacher page and forum post is listed the moment it exists. (It used to be a
hand-edited file listing the old /pages/*.html addresses.)

There is no updated_at column yet, so entries carry no <lastmod>; search
engines treat that as "unknown", which is fine.
"""
from xml.sax.saxutils import escape

from sqlalchemy.orm import Session

from app.repositories import forum, schools, teachers
from app.utils import school_path, site_url

# (path, changefreq, priority) for the public pages.
PUBLIC_PAGES = [
    ("/", "weekly", "1.0"),
    ("/donate", "weekly", "0.8"),
    ("/about", "monthly", "0.6"),
    ("/contact", "monthly", "0.6"),
    ("/partners", "monthly", "0.6"),
    ("/register", "monthly", "0.5"),
    ("/forum", "daily", "0.5"),
    ("/terms", "yearly", "0.2"),
]


def _url(path: str, changefreq: str, priority: str) -> str:
    return (f"  <url><loc>{escape(site_url(path))}</loc>"
            f"<changefreq>{changefreq}</changefreq><priority>{priority}</priority></url>")


def build(db: Session) -> str:
    urls = [_url(*page) for page in PUBLIC_PAGES]
    urls += [_url(f"/teacher/{url_id}", "weekly", "0.7") for url_id in teachers.all_url_ids(db)]
    # Only schools with at least one teacher page: an empty school page is thin content (and noindex).
    urls += [_url(school_path(school_id, name), "weekly", "0.6") for school_id, name in schools.with_teachers(db)]
    urls += [_url(f"/forum/posts/{post_id}", "weekly", "0.3") for post_id in forum.post_ids(db)]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls) + "\n</urlset>\n")
