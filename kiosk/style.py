"""디자인: 색, 글자 크기, 모서리. 웹의 CSS 와 거의 같은 QSS 라는 문법입니다.

[kind="main"] 은 widgets.py 에서 kind 를 "main" 으로 만든 버튼이나 글자에만 적용된다는 뜻입니다.
"""

STYLE = """
* { font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", "Noto Sans CJK KR"; font-size: 16px; color: #2b2233; }
QWidget#page, QWidget#list { background: #ffffff; }
QScrollArea { border: none; }

QWidget#header { background: #5b2a86; }
QLabel[kind="logo"]   { color: white; font-size: 24px; font-weight: bold; padding: 12px; }
QPushButton[kind="nav"] { background: #5b2a86; border: none; border-radius: 0; color: white; font-size: 18px; min-width: 70px; }
QLabel[kind="title"]  { font-size: 28px; font-weight: bold; }
QLabel[kind="notice"] { background: #f3ecf8; border-radius: 10px; padding: 10px; }
QLabel[kind="small"]  { color: #6b6175; font-size: 15px; }
QLabel[kind="number"] { color: #5b2a86; font-size: 96px; font-weight: bold; }

QPushButton { background: #f3ecf8; border: 2px solid #cdbbe0; border-radius: 12px; padding: 10px; }
QPushButton:pressed, QPushButton:checked { background: #5b2a86; color: white; }
QPushButton:disabled { background: #dddddd; border-color: #dddddd; color: #777777; }
QPushButton[kind="main"] { background: #5b2a86; border-color: #5b2a86; color: white; font-size: 20px; font-weight: bold; padding: 16px; }
QPushButton[kind="main"]:disabled { background: #dddddd; border-color: #dddddd; color: #777777; }
QPushButton[kind="big"]  { font-size: 26px; font-weight: bold; padding: 40px 10px; }
QToolButton { background: white; border: 2px solid #cdbbe0; border-radius: 12px; padding: 8px 2px; }
QToolButton:pressed { background: #f3ecf8; }
QPushButton[kind="method"] { font-size: 20px; font-weight: bold; padding: 8px 10px; }
QPushButton[kind="key"] { font-size: 24px; font-weight: bold; padding: 8px; }
QLabel[kind="input"]  { border: 2px solid #5b2a86; border-radius: 12px; font-size: 26px; font-weight: bold; padding: 8px; }
QLabel[kind="error"]  { color: #b3261e; }
QLabel[kind="paper"]  { background: white; border: 1px solid #cccccc; padding: 10px; font-size: 14px;
                        font-family: "GulimChe", "Noto Sans Mono CJK KR", "D2Coding", monospace; }
QWidget#shade { background: rgba(30, 15, 45, 170); }
QWidget#popup { background: white; border-radius: 16px; }
QPushButton[kind="step"] { font-size: 20px; font-weight: bold; padding: 4px; min-width: 36px; min-height: 32px; }
QPushButton[kind="start"], QPushButton[kind="start"]:pressed { background: #fbf4ea; border: none; border-radius: 0; }
QLabel[kind="welcome"] { color: #5b2a86; font-size: 34px; font-weight: bold; padding-top: 24px; }
QLabel[kind="touch"]  { background: #5b2a86; color: white; font-size: 28px; font-weight: bold; padding: 34px; }
QPushButton[kind="square"] { border-radius: 20px; }
QPushButton[kind="square"]:pressed { background: #cdbbe0; }
QLabel[kind="icon"]   { font-size: 40px; }
QLabel[kind="name"]   { font-size: 21px; font-weight: bold; }
"""
