
from flask import Blueprint, render_template

from ..security.decorators import role_required

staff = Blueprint("staff", __name__, url_prefix="/staff")


@staff.route("/")
@role_required("staff")
def dashboard():
    return render_template("staff_dashboard.html")
