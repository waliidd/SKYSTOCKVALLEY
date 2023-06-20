# prediction packages
from datetime import datetime
import seaborn as sns
import numpy as np
from keras.models import Sequential
from keras.layers import Dense, LSTM
from sklearn.preprocessing import MinMaxScaler
import matplotlib.pyplot as plt
import matplotlib
from pandas_datareader import data as pdr
import yfinance as yf
from pandas_datareader.data import DataReader

import plotly.io as pio
import plotly.graph_objects as go
import pandas as pd

from flask import Flask, request, redirect, session, url_for, flash, render_template
from flask_login import LoginManager, login_required, login_user, logout_user
from flask_login import AnonymousUserMixin, UserMixin, current_user
from wtforms.fields import EmailField, PasswordField, StringField, TextAreaField
from wtforms.validators import Email, DataRequired
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate, current
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms_alchemy import ModelForm
from flask_paginate import Pagination, get_page_parameter

from functions.openaccess import openaccess
from functions.news import newsinfo
import certifi
import subprocess
import requests
import datetime
import uuid
import json

# import for prediction
matplotlib.use('Agg')

sns.set_style('whitegrid')
plt.style.use("fivethirtyeight")
yf.pdr_override()

# create the extension
db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()

# create the app
app = Flask(__name__, static_url_path='/static/images/')

# app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///stockvalley.db"
app.config['SQLALCHEMY_DATABASE_URI'] = 'mssql+pymssql://sa:sqlserver@localhost/StockMarket'
app.config["SECRET_KEY"] = "uhfweiufhew"


# Disable Flask auto-reloading
# if __name__ == '__main__':
#     app.run(debug=False)

# initialize the app with the extension
db.init_app(app)
migrate.init_app(app, db, render_as_batch=True)
csrf.init_app(app)
login_manager.init_app(app)

# This code defines a function called flash_errors that is responsible for flashing form errors to the user.  For each field, it iterates through the list of errors and flashes an error message using the flash function. The error message includes the field label and the specific error message.


def flash_errors(form):
    """Flashes form errors"""
    for field, errors in form.errors.items():
        for error in errors:
            flash(u"Error in the %s field - %s" % (
                getattr(form, field).label.text,
                error
            ), 'error')


def create_tables():
    db.create_all()

# These register two blueprints named openaccess and newsinfo with the Flask application (app).


app.register_blueprint(openaccess)
app.register_blueprint(newsinfo)


class Deposit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    DepositReference = db.Column(db.String)
    DepositAmount = db.Column(db.Integer, nullable=False)
    DepositDate = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    InvestorID = db.Column(
        db.Integer, db.ForeignKey('user.id'), nullable=False)


class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    InvestorID = db.Column(
        db.Integer, db.ForeignKey('user.id'), nullable=False)
    CompanyCode = db.Column(db.String, nullable=False)
    Shares = db.Column(db.Integer, nullable=False)


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    Username = db.Column(db.String, unique=False, nullable=False, info={
                         'validators': [DataRequired()]})
    FirstName = db.Column(db.String, nullable=False,  info={
                          'validators': [DataRequired()]})
    LastName = db.Column(db.String, nullable=False,  info={
                         'validators': [DataRequired()]})
    Password = db.Column(db.String, nullable=False,
                         info={'form_field_class': PasswordField})
    ContactNumber = db.Column(db.Integer, nullable=False,  info={
                              'validators': [DataRequired()]})
    EmailAddress = db.Column(db.String, unique=False, nullable=False,
                             info={'form_field_class': EmailField, 'validators': [Email(), DataRequired()]})
    Age = db.Column(db.Integer, nullable=False, info={
                    'validators': [DataRequired()]})
    Gender = db.Column(db.String, nullable=False,
                       info={'choices': [('male', 'Male'), ('female', 'Female')], },)
    UserType = db.Column(db.String, nullable=False,
                         info={'choices': [('investor', 'Investor'), ('investment_adviser', 'Investment Adviser')], },)
    is_admin = db.Column(db.Boolean, default=False)
    # store in cents to avoid float errors
    balance = db.Column(db.Integer, default=0)
    deposits = db.relationship('Deposit', backref='investor')
    portfolios = db.relationship(
        'Portfolio', backref='investor', cascade="all, delete-orphan")
    messages = db.relationship('Message', backref='author')

    def has_portfolio(self, symbol):
        for portfolio in self.portfolios:
            if portfolio.CompanyCode == symbol:
                return portfolio
        return False

    def get_own_queries(self):
        messages = db.session.query(Message).filter(
            Message.author_id == current_user.id,
            Message.type == "topic",
            Message.privacy == "private").all()
        return messages

    def get_balance(self):
        return self.balance / 100


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, )
    description = db.Column(db.String,)
    privacy = db.Column(db.String, nullable=False,
                        default="public")  # public, private
    type = db.Column(db.String, nullable=False,
                     default="message")  # message, topic
    topic_id = db.Column(db.Integer, )  # if message
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    def get_author(self):
        return db.session.query(User).get(self.author_id)

    def get_topic_messages(self):
        messages = db.session.query(Message).filter(
            Message.topic_id == self.id).all()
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
            user = db.session.query(User).filter(
                User.EmailAddress == form.email.data).first()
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
    topics = db.session.query(Message).filter(
        Message.type == 'topic', Message.privacy == 'public').all()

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
    queries = db.session.query(Message).filter(Message.type == "topic",
                                               Message.privacy == 'private').all()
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


@app.route('/queries/delete/<qid>', methods=["GET"])
@login_required
def delete_query(qid):
    next_url = request.args.get('next')
    query = Message.query.get(qid)
    if not query:
        return 'wrong id'
    if current_user.id == query.author_id:
        db.session.delete(query)
        db.session.commit()
    else:
        return 'no permission'
    return redirect(next_url)


@app.route('/queries/edit/<mid>', methods=["POST"])
@login_required
def edit_message(mid):
    next_url = request.form['next']
    query = Message.query.get(mid)
    if not query:
        return 'wrong id'
    if current_user.id == query.author_id:
        query.description = request.form['description']
        try:
            if 'title' in request.form:
                query.title = request.form['title']
        except:
            pass
        db.session.commit()
    else:
        return 'no permission'
    return redirect(next_url)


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

     # Send a GET request to the FMP API to retrieve stock history for graph
        r = requests.get(
            f'https://financialmodelingprep.com/api/v3/historical-price-full/{symbol}?apikey=bf2c4cabdc8683a6350556ad440a4460')

        stock_data = r.json()['historical']

        stock_data_df = pd.DataFrame(stock_data)

        # Create candlestick chart
        fig = go.Figure(data=[go.Candlestick(
            x=stock_data_df['date'],
            open=stock_data_df['open'],
            high=stock_data_df['high'],
            low=stock_data_df['low'],
            close=stock_data_df['close'],

        )])

        # Volume bar trace
        fig.add_trace(go.Bar(
            x=stock_data_df['date'],
            y=stock_data_df['volume'],
            name='Volume',
            marker=dict(
                color='blue'  # Set the desired color for the volume bars
            )
        ))

        # Change line trace
        fig.add_trace(go.Scatter(
            x=stock_data_df['date'],
            y=stock_data_df['change'],
            name='Change',
            marker=dict(
                color='black'
            )
        ))

        fig.update_layout(
            title={
                'text': 'Stock Price Movement',
                'y': 0.95,  # Move the title slightly higher
                'x': 0.5,
                'xanchor': 'center',
                'yanchor': 'top'
            },
            font=dict(
                family="Arial, sans-serif",
                size=20,  # Increase the font size for better visibility
                color="#333333"  # Change the title color to a darker shade
            ),
            # Set a light gray background color
            plot_bgcolor='rgb(240, 240, 240)',
            xaxis=dict(
                # Set a semi-transparent gray grid color for x-axis
                gridcolor='rgba(200, 200, 200, 0.5)',
            ),
            yaxis=dict(
                # Set a semi-transparent gray grid color for y-axis
                gridcolor='rgba(200, 200, 200, 0.5)',
            ),
            legend=dict(
                font=dict(
                    family="Arial, sans-serif",
                    size=10,
                    color="#333333"
                ),
                # Set a semi-transparent white background color for the legend
                bgcolor='rgba(255, 255, 255, 0.7)',
                # Set a slightly transparent black border color for the legend
                bordercolor='rgba(0, 0, 0, 0.2)',
                borderwidth=10  # Add a border width to the legend
            ),
            height=800
        )

        plot_div = fig.to_html()

        # Render the template with the stock data and graph
        return render_template('stockinfo.html', data=data, symbol=symbol, plot_div=plot_div)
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
        data = [s for s in data if s['price']
                is not None and float(s['price']) >= float(min_price)]
    if max_price is not None:
        data = [s for s in data if s['price']
                is not None and float(s['price']) <= float(max_price)]

    # Search for stock information by symbol
    if symbol:
        data = [s for s in data if s['symbol'] == symbol]

    # Pagination
    page = request.args.get(get_page_parameter(), type=int, default=1)
    per_page = 50
    offset = (page - 1) * per_page
    total = len(data)
    pagination = Pagination(page=page, per_page=per_page,
                            total=total, css_framework='bootstrap5')

    # Render template with stock data
    return render_template('stocklists.html', data=data[offset:offset+per_page], min_price=min_price, max_price=max_price, symbol=symbol, pagination=pagination)


@app.route('/deposit')
@login_required
def deposit():
    return render_template('deposit.html')


@app.route('/deposit-amount', methods=['POST'])
@login_required
def deposit_amount():
    if request.method == 'POST':
        amount_in_cents = int(request.form['number']) * 100
        if current_user.balance is None:
            current_user.balance = 0

        current_user.balance += amount_in_cents

        deposit = Deposit(
            DepositReference=str(uuid.uuid4()),
            DepositAmount=amount_in_cents,
        )
        current_user.deposits.append(deposit)
        db.session.commit()
        return redirect(url_for('deposit'))


def get_share_data(symbol):
    url = f'https://financialmodelingprep.com/api/v3/quote/{symbol}?apikey=bf2c4cabdc8683a6350556ad440a4460'
    response = requests.get(url, verify=certifi.where())
    data = json.loads(response.content)
    return data


@app.route('/portfolio')
@login_required
def portfolio():

    companies = []
    share_values = []
    shares = []

    for portfolio in current_user.portfolios:
        stock = get_share_data(portfolio.CompanyCode)[0]
        share_value = stock.get('price')

        if share_value is not None:
            companies.append(portfolio.CompanyCode)
            share_values.append(share_value)
            shares.append(portfolio.Shares)

    # Creating the bar chart
    bar_fig = go.Figure([go.Bar(x=companies, y=share_values)])
    bar_fig.update_layout(
        title='Stock Data',
        xaxis_title='Company',
        yaxis_title='Share Value'
    )

    # Creating the pie chart
    pie_fig = go.Figure(data=[go.Pie(labels=companies, values=shares)])
    pie_fig.update_layout(title='Your Stock Holdings ')

    # Convert the figures to HTML
    bar_chart_html = pio.to_html(bar_fig, full_html=False)
    pie_chart_html = pio.to_html(pie_fig, full_html=False)

    context = {
        'get_share_data': get_share_data,
        'bar_chart_html': bar_chart_html,
        'pie_chart_html': pie_chart_html
    }

    return render_template('portfolio.html', **context)


@app.route('/buy-shares', methods=['POST'])
@login_required
def buy_shares():
    if request.method == 'POST':
        shares_str = request.form['stock_shares']
        if not shares_str:
            flash("Please enter a valid number of shares")
            return redirect(url_for('stockinfo'))
        shares = int(shares_str)
        symbol = request.form['stock_symbol']
        price = float(request.form['stock_price'])
        price_cents = int(price * 100)

        if (price_cents * shares > current_user.balance):
            flash(
                "Please refill your balance as you do not have sufficient funds to complete your transaction")
            return redirect(url_for('stockinfo'))

        current_user.balance -= (price_cents * shares)
        portfolio = current_user.has_portfolio(symbol)
        if portfolio:
            portfolio.Shares += shares
        else:
            portfolio = Portfolio(
                CompanyCode=symbol,
                Shares=shares
            )
            current_user.portfolios.append(portfolio)
        db.session.commit()
        return redirect(url_for('stockinfo'))


@app.route('/sell-shares', methods=['POST'])
@login_required
def sell_shares():
    if request.method == 'POST':
        shares = int(request.form['stock_shares'])
        symbol = request.form['stock_symbol']
        price = float(request.form['stock_price'])
        price_cents = int(price * 100)

        actual_portfolio = current_user.has_portfolio(symbol)
        if (shares > actual_portfolio.Shares):
            return redirect(url_for('portfolio'))

        current_user.balance += (price_cents * shares)
        actual_portfolio.Shares -= shares

        if actual_portfolio.Shares == 0:
            db.session.delete(actual_portfolio)
        db.session.commit()
        return redirect(url_for('portfolio'))


@app.route('/prediction', methods=['GET', 'POST'])
@login_required
def stock_prediction():
    # The tech stocks we'll use for this analysis
    tech_list = ['AAPL', 'GOOG', 'MSFT', 'AMZN']

    # Set up End and Start times for data grab
    end = datetime.datetime.now()
    start = datetime.datetime(end.year - 10, end.month, end.day)

    company_list = []
    company_name = ["APPLE", "GOOGLE", "MICROSOFT", "AMAZON"]

    for stock in tech_list:
        globals()[stock] = yf.download(stock, start, end)
        company_list.append(globals()[stock])

    for company, com_name in zip(company_list, company_name):
        company["company_name"] = com_name

    df = pd.concat(company_list, axis=0)

    # Closing Price
    plt.figure(figsize=(12, 9))
    plt.subplots_adjust(top=1.25, bottom=1.2)

    for i, company in enumerate(company_list, 1):
        plt.subplot(2, 2, i)
        company['Adj Close'].plot()
        plt.ylabel('Adj Close')
        plt.xlabel(None)
        # Add a newline character before the title
        plt.title(f"\nClosing Price of {tech_list[i - 1]}")
        plt.tight_layout()  # Add spacing between the title and the data

    plt.savefig('static/closing_price.png')
    plt.close()

    # Volume of Sales
    plt.figure(figsize=(12, 9))
    plt.subplots_adjust(top=1.25, bottom=1.2)

    for i, company in enumerate(company_list, 1):
        plt.subplot(2, 2, i)
        company['Volume'].plot()
        plt.ylabel('Volume')
        plt.xlabel(None)
        plt.title(f"\nSales Volume for {tech_list[i - 1]}")
        plt.tight_layout(pad=2.0, h_pad=0.5)
    plt.savefig('static/sales_volume.png')
    plt.close()

    # moving average (MA)
    ma_day = [10, 20, 50]

    for ma in ma_day:
        for company in company_list:
            column_name = f"MA for {ma} days"
            company[column_name] = company['Adj Close'].rolling(ma).mean()

    AAPL = company_list[0]
    GOOG = company_list[1]
    MSFT = company_list[2]
    AMZN = company_list[3]

    fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(12, 10))

    AAPL[['Adj Close', 'MA for 10 days', 'MA for 20 days',
          'MA for 50 days']].plot(ax=axes[0, 0])
    axes[0, 0].set_title('APPLE')

    GOOG[['Adj Close', 'MA for 10 days', 'MA for 20 days',
          'MA for 50 days']].plot(ax=axes[0, 1])
    axes[0, 1].set_title('GOOGLE')

    MSFT[['Adj Close', 'MA for 10 days', 'MA for 20 days',
          'MA for 50 days']].plot(ax=axes[1, 0])
    axes[1, 0].set_title('MICROSOFT')

    AMZN[['Adj Close', 'MA for 10 days', 'MA for 20 days',
          'MA for 50 days']].plot(ax=axes[1, 1])
    axes[1, 1].set_title('AMAZON')

    fig.tight_layout(pad=2.0)

    # Save the plot image with the specified filename
    plt.savefig('static/moving_average.png')
    plt.close()

    # overall look at the average daily return using a histogram. 

    # Calculate daily returns
    for company in company_list:
        if 'Daily Return' not in company.columns:
            company['Daily Return'] = company['Adj Close'].pct_change()

    # Plot the histogram
    plt.figure(figsize=(12, 9))

    for i, company in enumerate(company_list, 1):
        plt.subplot(2, 2, i)
        if 'Daily Return' in company.columns:
            company['Daily Return'].hist(bins=50)
            plt.xlabel('Daily Return')
            plt.ylabel('Counts')
            plt.title(f'\n{company_name[i - 1]}')

    plt.tight_layout(pad=2.0)

    # Save the plot image with the specified filename
    plt.savefig('static/daily_return_histogram.png')
    plt.close()

    if request.method == 'POST':
        # Retrieve the user input
        symbol = request.form.get('symbol')
        # Stock Predictions

        df = pdr.get_data_yahoo(symbol, start='2003-01-01',
                                end=datetime.datetime.now())
        data = df.filter(['Close'])
        dataset = data.values
        training_data_len = int(np.ceil(len(dataset) * .80))
        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled_data = scaler.fit_transform(dataset)

        # Create the training data set
        train_data = scaled_data[0:int(training_data_len), :]
        x_train = []
        y_train = []

        for i in range(60, len(train_data)):
            x_train.append(train_data[i-60:i, 0])
            y_train.append(train_data[i, 0])

        x_train, y_train = np.array(x_train), np.array(y_train)
        x_train = np.reshape(x_train, (x_train.shape[0], x_train.shape[1], 1))

        # Build the LSTM model
        model = Sequential()
        model.add(LSTM(128, return_sequences=True,
                       input_shape=(x_train.shape[1], 1)))
        model.add(LSTM(64, return_sequences=False))
        model.add(Dense(25))
        model.add(Dense(1))
        model.compile(optimizer='adam', loss='mean_squared_error')

        # Train the model
        model.fit(x_train, y_train, batch_size=1, epochs=1)

        # Create the testing data set
        test_data = scaled_data[training_data_len - 60:, :]
        x_test = []

        for i in range(60, len(test_data)):
            x_test.append(test_data[i-60:i, 0])

        x_test = np.array(x_test)
        x_test = np.reshape(x_test, (x_test.shape[0], x_test.shape[1], 1))

        # Get the models predicted price values
        predictions = model.predict(x_test)
        predictions = scaler.inverse_transform(predictions)

        # Plot the data
        train = data[:training_data_len]
        valid = data[training_data_len:]
        valid['Predictions'] = predictions

        # plt.figure(figsize=(16, 6))
        # plt.title('Model')
        # plt.xlabel('Date', fontsize=18)
        # plt.ylabel('Close Price USD ($)', fontsize=18)
        # plt.plot(train['Close'])
        # plt.plot(valid[['Close', 'Predictions']])
        # plt.legend(['Train', 'Val', 'Predictions'], loc='lower right')
        # plt.savefig('static/stock_prediction.png')
        # plt.close()

        # Create the figure
        fig = go.Figure(
            layout=go.Layout(
                width=1100,  # width in pixels
                height=600  # height in pixels
            )
        )

        fig.add_trace(go.Scatter(
            x=train.index, y=train['Close'], name='Train'))
        fig.add_trace(go.Scatter(x=valid.index, y=valid['Close'], name='Val'))
        fig.add_trace(go.Scatter(
            x=valid.index, y=valid['Predictions'], name='Predictions'))
        fig.update_layout(title='Model', xaxis_title='Date',
                          yaxis_title='Close Price USD ($)')

        plot_div = fig.to_html()
        return render_template('prediction.html', plot_div=plot_div)
    else:

        return render_template('prediction.html')
