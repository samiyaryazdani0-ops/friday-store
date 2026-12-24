
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return """
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <title>Web Assistant</title>
    </head>
    <body style="font-family:Tahoma; text-align:center; margin-top:100px;">
        <h1>سلام! به Web Assistant خوش آمدید</h1>
        <p>سرور Flask با موفقیت اجرا شده است.</p>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(debug=True)
