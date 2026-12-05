
from flask import Blueprint, render_template

from ..security.decorators import role_required

admin = Blueprint("admin", __name__, url_prefix="/admin")


@admin.route("/")
@role_required("admin")
def dashboard():
    return render_template("admin_dashboard.html")
