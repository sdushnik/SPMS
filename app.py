import os
from datetime import date
import psycopg2
from flask import Flask, render_template, request, session
import admin, auth, student, instructor, advisor, profile
import services as svc
from charts import forecast_chart, line_chart
from forecast.predict import model_info
from db import close_db, commit_db, get_db, init_db, rollback_db


def create_app():
    app = Flask(__name__)
    app.config.from_object("config")
    if app.config["SECRET_KEY"] == "pm-project-demo-secret":
        print("WARNING: using the demo SECRET_KEY. Set SPMS_SECRET_KEY before any real deployment.")
    app.teardown_appcontext(close_db)

    app.register_blueprint(auth.bp)
    app.register_blueprint(student.bp)
    app.register_blueprint(instructor.bp)
    app.register_blueprint(advisor.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(profile.bp)
    app.jinja_env.globals["csrf_token"] = admin.csrf_token
    app.jinja_env.globals["line_chart"] = line_chart
    app.jinja_env.globals["forecast_chart"] = forecast_chart
    app.jinja_env.globals["forecast_model_info"] = model_info

    @app.before_request
    def refresh_alerts():
        """Re-evaluate warning (student) and high-risk (advisor) rules when a page opens.

        Stories 17 and 18: alerts appear as soon as the data meets a rule and are resolved
        when it no longer does. Only page views (GET) trigger it; other roles have no alerts.
        """
        if (request.method != "GET" or request.endpoint in (None, "static", "profile.photo")
                or session.get("role") not in ("Student", "Academic Advisor")):
            return
        try:
            svc.sync_alerts(get_db(), session["user_id"], session["role"])
            commit_db()
        except psycopg2.Error:       # e.g. the account was deleted while still logged in
            rollback_db()

    @app.context_processor
    def alert_badge():
        """Unread alert count (Warnings / Alerts) and unread message count (Messages)."""
        role, user_id = session.get("role"), session.get("user_id")
        if role in ("Student", "Academic Advisor") and user_id:
            try:
                db = get_db()
                return {"unread_alerts": svc.unread_alert_count(db, user_id),
                        "unread_messages": svc.unread_message_count(db, user_id)
                        if role == "Student" else 0}
            except psycopg2.Error:
                rollback_db()
        return {"unread_alerts": 0, "unread_messages": 0}

    @app.context_processor
    def profile_info():
        """The logged-in user's profile photo (file name) for the top bar and sidebar."""
        user_id = session.get("user_id")
        if user_id:
            try:
                row = get_db().execute("SELECT photo FROM users WHERE id = %s",
                                       (user_id,)).fetchone()
                return {"me_photo": row["photo"] if row else None}
            except psycopg2.Error:
                rollback_db()
        return {"me_photo": None}

    @app.template_filter("pretty_date")
    def pretty_date(value):
        return date.fromisoformat(value).strftime("%a, %d %b")

    @app.template_filter("when")
    def when(value):
        return value.strftime("%d %b %Y, %H:%M") if value else ""

    @app.template_filter("short_date")
    def short_date(value):
        return date.fromisoformat(value).strftime("%d.%m")

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("errors/error.html", code=403, title="Access denied",
                               message="Your account does not have permission to open this page."), 403

    @app.errorhandler(400)
    def bad_request(_e):
        return render_template("errors/error.html", code=400, title="Request expired",
                               message="The form could not be verified. Go back, reload the page and try again."), 400

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("errors/error.html", code=413, title="File too large",
                               message="The file is larger than the allowed upload size."), 413

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("errors/error.html", code=404, title="Page not found",
                               message="This page does not exist, or you do not have access to it."), 404

    init_db(app)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("SPMS_DEBUG", "0") == "1", port=5001)
