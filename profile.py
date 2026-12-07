"""My profile (Sprint 8b): every role can change their profile photo; only the administrator
can change a display name (staff and students ask the administrator, or the admin edits it
in Users)."""
import hmac
import os
import uuid
from functools import wraps

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)
from db import commit_db, get_db

bp = Blueprint("profile", __name__, url_prefix="/profile")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


@bp.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


def _avatar_dir():
    return os.path.join(current_app.config["UPLOAD_DIR"], "avatars")


def _image_type(head):
    """File type from the first bytes (the file name alone is not trusted), or None."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:3] == b"\xff\xd8\xff":
        return "jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def _remove_photo_file(name):
    if name:
        try:
            os.remove(os.path.join(_avatar_dir(), name))
        except OSError:
            pass


def _user():
    return get_db().execute("SELECT id, name, email, role, photo FROM users WHERE id = %s",
                            (session["user_id"],)).fetchone()


@bp.route("", methods=["GET", "POST"])
@login_required
def edit():
    """Show the profile. Only an administrator can change the display name."""
    user = _user()
    if user is None:
        abort(404)
    can_edit_name = user["role"] == "Admin"
    if request.method == "POST" and not can_edit_name:
        abort(403)                    # students, instructors and advisors cannot rename themselves
    cfg = current_app.config
    name = user["name"]
    errors = []
    if request.method == "POST":
        name = " ".join(request.form.get("name", "").split())     # trim and collapse spaces
        if len(name) < cfg["NAME_MIN"] or len(name) > cfg["NAME_MAX"]:
            errors.append(f"Enter a name of {cfg['NAME_MIN']} to {cfg['NAME_MAX']} characters.")
        elif not name.isprintable():
            errors.append("The name contains characters that are not allowed.")
        if not errors:
            get_db().execute("UPDATE users SET name = %s WHERE id = %s", (name, user["id"]))
            commit_db()
            session["name"] = name
            flash("Your name was updated.", "success")
            return redirect(url_for("profile.edit"))
    return render_template("profile.html", user=user, name=name, errors=errors,
                           can_edit_name=can_edit_name,
                           photo_max_mb=cfg["PHOTO_MAX_BYTES"] // (1024 * 1024)), (
        400 if errors else 200)


@bp.route("/photo")
@login_required
def photo():
    """The logged-in user's own photo."""
    user = _user()
    if user is None or not user["photo"]:
        abort(404)
    response = send_from_directory(_avatar_dir(), user["photo"])
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, max-age=86400"   # the URL changes per upload
    return response


@bp.route("/photo/upload", methods=["POST"])
@login_required
def photo_upload():
    cfg = current_app.config
    upload = request.files.get("photo")
    if upload is None or not upload.filename:
        flash("Choose a photo first.", "error")
        return redirect(url_for("profile.edit"))
    data = upload.read(cfg["PHOTO_MAX_BYTES"] + 1)
    if len(data) > cfg["PHOTO_MAX_BYTES"]:
        flash(f"The photo is larger than {cfg['PHOTO_MAX_BYTES'] // (1024 * 1024)} MB.", "error")
        return redirect(url_for("profile.edit"))
    kind = _image_type(data[:16])
    if kind is None:
        flash("Use a PNG, JPG, GIF or WebP image.", "error")
        return redirect(url_for("profile.edit"))
    os.makedirs(_avatar_dir(), exist_ok=True)
    stored = f"{uuid.uuid4().hex}.{kind}"
    with open(os.path.join(_avatar_dir(), stored), "wb") as handle:
        handle.write(data)
    db = get_db()
    old = db.execute("SELECT photo FROM users WHERE id = %s", (session["user_id"],)).fetchone()
    db.execute("UPDATE users SET photo = %s WHERE id = %s", (stored, session["user_id"]))
    commit_db()
    _remove_photo_file(old["photo"] if old else None)
    flash("Your photo was updated.", "success")
    return redirect(url_for("profile.edit"))


@bp.route("/photo/remove", methods=["POST"])
@login_required
def photo_remove():
    db = get_db()
    old = db.execute("SELECT photo FROM users WHERE id = %s", (session["user_id"],)).fetchone()
    db.execute("UPDATE users SET photo = NULL WHERE id = %s", (session["user_id"],))
    commit_db()
    _remove_photo_file(old["photo"] if old else None)
    flash("Your photo was removed.", "success")
    return redirect(url_for("profile.edit"))
