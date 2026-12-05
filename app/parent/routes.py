
from flask import Blueprint, render_template

from ..security.decorators import role_required

parent = Blueprint("parent", __name__, url_prefix="/parent")


@parent.route("/")
@role_required("parent")
def dashboard():
    return render_template("parent_dashboard.html")
