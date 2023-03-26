from flask import Blueprint, render_template
openaccess = Blueprint(
    "openaccess", __name__, static_folder="static", template_folder="templates"
)

@openaccess.route('/Aboutus', methods=["GET", "POST"])
def About():
    return render_template("About.html")


@openaccess.route('/Chooseus', methods=["GET", "POST"])
def Chooseus():
    return render_template("Chooseus.html")