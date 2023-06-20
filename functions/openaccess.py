from flask import Blueprint, render_template
openaccess = Blueprint(
    "openaccess", __name__, static_folder="static", template_folder="templates"
)

# This section contains pages that does not require any login and is available to view to everyone


@openaccess.route('/Aboutus', methods=["GET", "POST"])
def About():
    return render_template("About.html")


@openaccess.route('/Chooseus', methods=["GET", "POST"])
def Chooseus():
    return render_template("Chooseus.html")
