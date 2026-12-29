"""디자인: 색, 글자 크기, 모서리. 웹의 CSS 와 거의 같은 QSS 라는 문법입니다.

[kind="main"] 은 widgets.py 에서 kind 를 "main" 으로 만든 버튼이나 글자에만 적용된다는 뜻입니다.
"""

STYLE = """
* { font-family: "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", "Noto Sans CJK KR"; font-size: 16px; color: #2b2233; }
QWidget#page, QWidget#list { background: #ffffff; }
QScrollArea { border: none; }

QLabel[kind="logo"]   { background: #5b2a86; color: white; font-size: 26px; font-weight: bold; padding: 14px; }
QLabel[kind="title"]  { font-size: 28px; font-weight: bold; }
QLabel[kind="notice"] { background: #f3ecf8; border-radius: 10px; padding: 14px; }
QLabel[kind="small"]  { color: #6b6175; font-size: 13px; }
QLabel[kind="number"] { color: #5b2a86; font-size: 96px; font-weight: bold; }

QPushButton { background: #f3ecf8; border: 2px solid #f3ecf8; border-radius: 12px; padding: 10px; }
QPushButton:pressed, QPushButton:checked { background: #5b2a86; color: white; }
QPushButton:disabled { background: #dddddd; border-color: #dddddd; color: #777777; }
QPushButton[kind="main"] { background: #5b2a86; border-color: #5b2a86; color: white; font-size: 20px; font-weight: bold; padding: 16px; }
QPushButton[kind="main"]:disabled { background: #dddddd; border-color: #dddddd; color: #777777; }
QPushButton[kind="big"]  { font-size: 26px; font-weight: bold; padding: 40px 10px; }
QPushButton[kind="menu"] { background: white; border-color: #e3d8ec; font-size: 17px; padding: 20px 2px; }
QPushButton[kind="menu"]:pressed { background: #f3ecf8; color: #2b2233; }
QPushButton[kind="step"] { font-size: 20px; font-weight: bold; padding: 4px; min-width: 36px; min-height: 32px; }
QPushButton[kind="start"] { background: #5b2a86; border: none; border-radius: 0; color: white; font-size: 34px; font-weight: bold; }
"""
