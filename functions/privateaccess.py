from flask import Blueprint, redirect, render_template, request, url_for, flash
from flask_login import current_user, login_required
from flask_sqlalchemy import SQLAlchemy
from wtforms_alchemy import ModelForm
from flask_wtf import FlaskForm
from wtforms.fields import StringField
from wtforms.fields import TextAreaField
from wtforms.validators import DataRequired


privateaccess = Blueprint(
    "privateaccess", __name__, static_folder="static", template_folder="templates"
)

# db = SQLAlchemy()

# def flash_errors(form):
#     """Flashes form errors"""
#     for field, errors in form.errors.items():
#         for error in errors:
#             flash(u"Error in the %s field - %s" % (
#                 getattr(form, field).label.text,
#                 error
#             ), 'error')
            

# class Message(db.Model):
#     id = db.Column(db.Integer, primary_key=True)
#     title = db.Column(db.String, )
#     description = db.Column(db.String,)
#     privacy = db.Column(db.String, nullable=False, default="public") # public, private
#     type = db.Column(db.String, nullable=False, default="message") # message, topic
#     topic_id = db.Column(db.Integer, ) # if message
#     author_id = db.Column(db.Integer, db.ForeignKey('user.id'))

# class TopicForm(FlaskForm):
#     title = StringField(validators=[DataRequired()])
#     description = TextAreaField(validators=[DataRequired()])

# class MessageForm(FlaskForm):
#     message = TextAreaField(validators=[DataRequired()])


# @privateaccess.route('/forum', methods=["GET", "POST"])
# @login_required
# def forum():
#     form = TopicForm()
#     if request.method == "POST":
#         if form.validate_on_submit():
#             topic = Message(
#                 title=form.title.data, 
#                 description=form.description.data,
#                 type="topic",
#                 author_id=current_user.id)
#             db.session.add(topic)
#             db.session.commit()
#         else:
#             flash_errors(form)
#     topics = db.session.query(Message).filter(Message.type=='topic', Message.privacy=='public').all()
    
#     context = locals()
#     return render_template("forum.html", **context)


# @privateaccess.route('/forum/view/<topic_id>', methods=["GET", "POST"])
# @login_required
# def forum_view(topic_id):
#     form = MessageForm()
#     topic = db.session.query(Message).get(topic_id)
#     if topic is None:
#         flash('topic does not exists')
#         return redirect(url_for('forum'))
#     elif ((topic.type != 'topic') and (topic.privacy != 'public')):
#         flash('you cannot access this topic')
#         return redirect(url_for('forum'))

#     if request.method == "POST":
#         if form.validate_on_submit():
#             message = Message(
#                 description=form.message.data,
#                 type="message",
#                 author_id=current_user.id,
#                 privacy="public",
#                 topic_id=topic.id)
#             db.session.add(message)
#             db.session.commit()
#         else:
#             flash_errors(form)
#             return redirect(url_for('forum'))
#     context = locals()
#     return render_template("view_forum_topic.html", **context)


# @privateaccess.route('/queries', methods=["GET", "POST"])
# @login_required
# def queries():
#     form = TopicForm()
#     if request.method == "POST":
#         if form.validate_on_submit():
#             topic = Message(
#                 title=form.title.data, 
#                 description=form.description.data,
#                 type="topic",
#                 author_id=current_user.id,
#                 privacy="private")
#             db.session.add(topic)
#             db.session.commit()
#         else:
#             flash_errors(form)
#     queries = db.session.query(Message).filter(Message.type=="topic", 
#     Message.privacy=='private').all()
#     context = locals()
#     return render_template("query.html", **context)

# @privateaccess.route('/queries/view/<topic_id>', methods=["GET", "POST"])
# @login_required
# def query_view(topic_id):
#     form = MessageForm()
#     topic = db.session.query(Message).get(topic_id)
#     if topic is None:
#         flash('topic does not exists')
#         return redirect(url_for('queries'))
#     elif (
#         (topic.type != 'topic') and 
#         (topic.privacy != 'private')):
#         if (not (topic.author_id == current_user.id or current_user.UserType == 'investment_adviser')):
#             flash('you cannot access this topic')
#             return redirect(url_for('queries'))

#     if request.method == "POST":
#         if form.validate_on_submit():
#             message = Message(
#                 description=form.message.data,
#                 type="message",
#                 author_id=current_user.id,
#                 privacy="private",
#                 topic_id=topic.id)
#             db.session.add(message)
#             db.session.commit()
#         else:
#             flash_errors(form)
#             return redirect(url_for('forum'))
#     context = locals()
#     return render_template("view_query_topic.html", **context)

# def get_own_queries(self):
#     messages = db.session.query(Message).filter(
#         Message.author_id == current_user.id,
#         Message.type == "topic",
#         Message.privacy == "private").all()
#     return messages