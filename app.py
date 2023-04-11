from functools import wraps
import certifi
from flask import Flask, request, redirect, session, url_for, flash,jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate, current
import sqlalchemy
from wtforms_alchemy import ModelForm
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from flask import render_template
from wtforms.fields import EmailField
from wtforms.fields import PasswordField
from wtforms.fields import StringField
from wtforms.fields import TextAreaField
from wtforms.validators import Email
from wtforms.validators import DataRequired
from flask_login import LoginManager, login_required
from flask_login import login_user
from flask_login import logout_user
from flask_login import AnonymousUserMixin
from flask_login import UserMixin
from flask_login import current_user
from newsapi import NewsApiClient
from functions.openaccess import openaccess
from functions.news import newsinfo
from functions.privateaccess import privateaccess
import subprocess
import requests
from urllib.request import urlopen
# stock packages
import streamlit as st
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import json
import plotly
import plotly.express as px
import yfinance as yf
from flask_paginate import Pagination, get_page_parameter
from wtforms import PasswordField, validators
from wtforms.validators import DataRequired, Length, Regexp


# from functions.userprofile import userprofile

# create the extension
db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()

# create the app
app = Flask(__name__, static_url_path='/static/images/')
# configure the SQLite database, relative to the app instance folder
# app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///stockvalley.db"
# app.config["SECRET_KEY"] = "uhfweiufhew"

app.config['SQLALCHEMY_DATABASE_URI'] = 'mssql+pymssql://sa:sqlserver@localhost/StockMarket'
app.config["SECRET_KEY"] = "uhfweiufhew"

# initialize the app with the extension
db.init_app(app)
migrate.init_app(app, db, render_as_batch=True)
csrf.init_app(app)
login_manager.init_app(app)


def flash_errors(form):
    """Flashes form errors"""
    for field, errors in form.errors.items():
        for error in errors:
            flash(u"Error in the %s field - %s" % (
                getattr(form, field).label.text,
                error
            ), 'error')

@app.before_first_request
def create_tables():
    db.create_all()

# app.register_blueprint(openaccess, url_prefix="/")
app.register_blueprint(openaccess)
app.register_blueprint(newsinfo)
app.register_blueprint(privateaccess)



class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    Username = db.Column(db.String, unique=False, nullable=False, info={'validators': [DataRequired()]})
    FirstName = db.Column(db.String, nullable=False,  info={'validators': [DataRequired()]})
    LastName = db.Column(db.String, nullable=False,  info={'validators': [DataRequired()]})
    Password = db.Column(db.String, nullable=False,
    info={'form_field_class': PasswordField})
    ContactNumber = db.Column(db.Integer, nullable=False,  info={'validators': [DataRequired()]})
    EmailAddress = db.Column(db.String, unique=False, nullable=False,
    info={'form_field_class': EmailField, 'validators': [Email(), DataRequired()]})
    Age = db.Column(db.Integer, nullable=False, info={'validators': [DataRequired()]})
    Gender = db.Column(db.String, nullable=False,
    info={'choices': [('male', 'Male'), ('female', 'Female')], },)
    UserType = db.Column(db.String, nullable=False,
    info={'choices': [('investor', 'Investor'), ('investment_adviser', 'Investment Adviser')], },)
    is_admin = db.Column(db.Boolean, default=False)

    messages = db.relationship('Message', backref='author')

# Password = db.Column(db.String, nullable=False,
#     info={'form_field_class': PasswordField('Password', validators=[
#         DataRequired(),
#         Length(min=8, max=30),
#         Regexp(
#             "^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#$%^&*()_+])",
#             message="Password must include at least one lowercase letter, one uppercase letter, one number, and one special character"
#         )
#     ])})

    def get_own_queries(self):
        messages = db.session.query(Message).filter(
            Message.author_id == current_user.id,
            Message.type == "topic",
            Message.privacy == "private").all()
        return messages

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, )
    description = db.Column(db.String,)
    privacy = db.Column(db.String, nullable=False, default="public") # public, private
    type = db.Column(db.String, nullable=False, default="message") # message, topic
    topic_id = db.Column(db.Integer, ) # if message
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))


    def get_author(self):
        return db.session.query(User).get(self.author_id)

    def get_topic_messages(self):
        messages = db.session.query(Message).filter(Message.topic_id == self.id).all()
        return messages

    def is_current_user_author(self):
        return current_user.id == self.author_id

    
    


@login_manager.user_loader
def user_loader(user_id):
    """Given *user_id*, return the associated User object.

    :param unicode user_id: user_id (email) user to retrieve

    """
    return User.query.get(user_id)

class AnonymousUser(AnonymousUserMixin):
    """Anonymous user class"""

    def __init__(self):
        self.Username = "guest"
        self.email = "<anonymous-user-no-email>"


    @property
    def is_admin(self):
        return False

    def __repr__(self):
        return f"<AnonymousUser {self.Username}>"

login_manager.anonymous_user = AnonymousUser
login_manager.login_view = 'login'



class UserForm(ModelForm, FlaskForm):
    class Meta:
        model = User
        exclude = ['is_admin']

@app.route('/signup', methods=["GET", "POST"])
def signup():
    form = UserForm()

    if request.method == "POST":
        if form.validate_on_submit():
            user = User()
            form.populate_obj(user) 
            db.session.add(user)
            db.session.commit()
            return redirect(url_for('login'))
        else:
            flash_errors(form)
            return redirect(url_for('login'))
    

    context = locals()
    return render_template("signup.html", **context)


class LoginForm(FlaskForm):
    email = EmailField(validators=[DataRequired()])
    password = PasswordField(validators=[DataRequired()])

@app.route('/login', methods=["GET", "POST"])
def login():
    form = LoginForm()

    if request.method == "POST":
        if form.validate_on_submit():
            user = db.session.query(User).filter(User.EmailAddress == form.email.data).first()
            if user is None:
                flash('User does not exists')
                return redirect(url_for('home'))
            else:
                if user.Password == form.password.data:

                    login_user(user)
                    return redirect(url_for('home'))
                else:
                    flash('Wrong password')
                    return redirect(url_for('login'))


    context = locals()
    return render_template("login.html", **context)

@app.route('/logout', methods=["GET", "POST"])
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/', methods=["GET", "POST"])
def home():
    return render_template("home.html")

@app.route('/profile', methods=["GET", "POST"])
@login_required
def profile():
    form = UserForm(obj=current_user)
    if request.method == "POST":
        user = db.session.query(User).get(current_user.id)
        form.populate_obj(user)
        db.session.commit()
        flash('Profile updated successfully')
    context = locals()
    return render_template("profile.html", **context)


class TopicForm(FlaskForm):
    title = StringField(validators=[DataRequired()])
    description = TextAreaField(validators=[DataRequired()])

class MessageForm(FlaskForm):
    message = TextAreaField(validators=[DataRequired()])

@app.route('/forum', methods=["GET", "POST"])
@login_required
def forum():
    form = TopicForm()
    if request.method == "POST":
        if form.validate_on_submit():
            topic = Message(
                title=form.title.data, 
                description=form.description.data,
                type="topic",
                author_id=current_user.id)
            db.session.add(topic)
            db.session.commit()
        else:
            flash_errors(form)
    topics = db.session.query(Message).filter(Message.type=='topic', Message.privacy=='public').all()
    
    context = locals()
    return render_template("forum.html", **context)


@app.route('/forum/view/<topic_id>', methods=["GET", "POST"])
@login_required
def forum_view(topic_id):
    form = MessageForm()
    topic = db.session.query(Message).get(topic_id)
    if topic is None:
        flash('topic does not exists')
        return redirect(url_for('forum'))
    elif ((topic.type != 'topic') and (topic.privacy != 'public')):
        flash('you cannot access this topic')
        return redirect(url_for('forum'))

    if request.method == "POST":
        if form.validate_on_submit():
            message = Message(
                description=form.message.data,
                type="message",
                author_id=current_user.id,
                privacy="public",
                topic_id=topic.id)
            db.session.add(message)
            db.session.commit()
        else:
            flash_errors(form)
            return redirect(url_for('forum'))
    context = locals()
    return render_template("view_forum_topic.html", **context)




@app.route('/queries', methods=["GET", "POST"])
@login_required
def queries():
    form = TopicForm()
    if request.method == "POST":
        if form.validate_on_submit():
            topic = Message(
                title=form.title.data, 
                description=form.description.data,
                type="topic",
                author_id=current_user.id,
                privacy="private")
            db.session.add(topic)
            db.session.commit()
        else:
            flash_errors(form)
    queries = db.session.query(Message).filter(Message.type=="topic", 
    Message.privacy=='private').all()
    context = locals()
    return render_template("query.html", **context)

@app.route('/queries/view/<topic_id>', methods=["GET", "POST"])
@login_required
def query_view(topic_id):
    form = MessageForm()
    topic = db.session.query(Message).get(topic_id)
    if topic is None:
        flash('topic does not exists')
        return redirect(url_for('queries'))
    elif (
        (topic.type != 'topic') and 
        (topic.privacy != 'private')):
        if (not (topic.author_id == current_user.id or current_user.UserType == 'investment_adviser')):
            flash('you cannot access this topic')
            return redirect(url_for('queries'))

    if request.method == "POST":
        if form.validate_on_submit():
            message = Message(
                description=form.message.data,
                type="message",
                author_id=current_user.id,
                privacy="private",
                topic_id=topic.id)
            db.session.add(message)
            db.session.commit()
        else:
            flash_errors(form)
            return redirect(url_for('forum'))
    context = locals()
    return render_template("view_query_topic.html", **context)


@app.route('/stocks', methods=["GET", "POST"])
@login_required
def stock():
     msft = yf.Ticker("MSFT")
     data = msft.history(period="1m", interval="1m")
     AMZ = yf.Ticker("AMZN")
     data2 = AMZ.history(period="1m", interval="1m")
    
    # pass the information to the template context
     return render_template("stock.html", data=data,data2=data)

#  Define the root route
@app.route('/teststock')
@login_required
def index():
    return render_template('teststock.html')

@app.route('/ststock')
@login_required
def my_streamlit_app():
    # Start Streamlit as a subprocess
    # the first argument 'streamlit' represents the Streamlit command, the second argument 'run' specifies that we want to run a Streamlit app, and the third argument 'stock.py' specifies the name of the Streamlit app file that we want to run.
    subprocess.Popen(['streamlit', 'run', 'stock.py'])
    return render_template('streamlit.html')


@app.route('/stockinfo', methods=['GET', 'POST'])
@login_required
def stockinfo():
    if request.method == 'POST':
        # Retrieve the user input
        symbol = request.form.get('symbol')
        
        # Send a GET request to the FMP API to retrieve stock data
        url = f'https://financialmodelingprep.com/api/v3/quote/{symbol}?apikey=bf2c4cabdc8683a6350556ad440a4460'
        response = requests.get(url, verify=certifi.where())
        data = json.loads(response.content)
        
        # Render the template with the stock data
        return render_template('stockinfo.html', data=data, symbol=symbol)
    else:
        return render_template('stockinfo.html')



@app.route('/companyprofile', methods=['GET', 'POST'])
@login_required
def companyprofile():
    if request.method == 'POST':
        # Retrieve the user input
        company = request.form.get('symbol')
        # Send a GET request to the FMP API to retrieve company data
        url = f'https://financialmodelingprep.com/api/v3/profile/{company}?apikey=bf2c4cabdc8683a6350556ad440a4460'
        response = requests.get(url, verify=certifi.where())
        data = json.loads(response.content)
        # Render the template with the stock data
        return render_template('companyprofile.html', data=data, symbol=company)
    else:
        return render_template('companyprofile.html')
       

@app.route('/stocklists', methods=['GET'])
@login_required
def stocklists():
    # Fetch real-time stock data from API
    url = 'https://financialmodelingprep.com/api/v3/stock/list?apikey=bf2c4cabdc8683a6350556ad440a4460'
    response = requests.get(url, verify=certifi.where())
    data = json.loads(response.content)
    
    # Get filter and search parameters from request
    min_price = request.args.get('min_price')
    max_price = request.args.get('max_price')
    symbol = request.args.get('symbol')
    
    # Filter stock data by price
    
    if min_price is not None:
        data = [s for s in data if s['price'] is not None and float(s['price']) >= float(min_price)]
    if max_price is not None:
        data = [s for s in data if s['price'] is not None and float(s['price']) <= float(max_price)]
    
    # Search for stock information by symbol
    if symbol:
        data = [s for s in data if s['symbol'] == symbol]
    
    # Pagination
    page = request.args.get(get_page_parameter(), type=int, default=1)
    per_page = 50
    offset = (page - 1) * per_page
    total = len(data)
    pagination = Pagination(page=page, per_page=per_page, total=total, css_framework='bootstrap5')
    
    # Render template with stock data
    return render_template('stocklists.html', data=data[offset:offset+per_page], min_price=min_price, max_price=max_price, symbol=symbol, pagination=pagination)

