from flask import Blueprint, render_template
from flask_login import current_user, login_required
from newsapi import NewsApiClient
newsinfo = Blueprint(
    "news", __name__, static_folder="static", template_folder="templates"
)

# newsapi is used to fetch stock newsinfo making use of an api key


@newsinfo.route('/news', methods=["GET", "POST"])
@login_required
def stocknews():

    if current_user.is_authenticated:
        newsapi = NewsApiClient(api_key="a12fca56d4a649c2adee2b60f93c97bc")
        # top = newsapi.get_top_headlines(sources="bbc-news")
        top = newsapi.get_everything(
            q='stock market investors&from =2023-05-10', sort_by='relevancy')
        # top = newsapi.get_everything(
        #     q="stocks investing investor &from =2023-05-10")

        l = top["articles"]
        title = []
        desc = []
        img = []
        doclink = []

        for i in range(len(l)):
            f = l[i]
            title.append(f["title"])
            desc.append(f["description"])
            img.append(f["urlToImage"])
            doclink.append(f["url"])

        mylist = zip(title, desc, img, doclink)

    context = locals()
    return render_template("news.html", **context)
