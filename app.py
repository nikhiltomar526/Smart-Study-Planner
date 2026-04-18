from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
import random
import os
from datetime import datetime

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch

app = Flask(__name__)
app.secret_key = "studyplanner2024"

# ─────────────────────────────────────────
#  DATABASE
# ─────────────────────────────────────────
def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT,
            subjects   TEXT,
            hours      INTEGER,
            created_at TEXT DEFAULT ''
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS streaks (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT,
            date          TEXT,
            hours_studied REAL
        )
    """)
    for col in [("priority", "TEXT DEFAULT ''"), ("created_at", "TEXT DEFAULT ''")]:
        try:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col[0]} {col[1]}")
        except Exception:
            pass
    conn.commit()
    conn.close()

init_db()

# ─────────────────────────────────────────
#  STUDY TIPS
# ─────────────────────────────────────────
SUBJECT_TIPS = {
    "python":    ["Practice coding daily", "Build small projects", "Read official docs"],
    "math":      ["Solve 10 problems daily", "Understand concepts first", "Use graph paper"],
    "physics":   ["Draw diagrams", "Relate to real life", "Solve numericals daily"],
    "chemistry": ["Learn periodic table", "Practice balancing equations", "Use flashcards"],
    "english":   ["Read newspapers daily", "Write short essays", "Learn 5 new words/day"],
    "history":   ["Make timelines", "Use mnemonics", "Read story-style"],
    "biology":   ["Draw diagrams", "Use color coding", "Relate to body functions"],
    "computer":  ["Practice typing", "Code daily", "Read documentation"],
    "science":   ["Watch experiment videos", "Make concise notes", "Relate to daily life"],
    "default":   ["Stay consistent", "Take short breaks (Pomodoro)", "Review notes daily"],
}

def get_tips(subject):
    key = subject.lower().strip()
    for k in SUBJECT_TIPS:
        if k in key:
            return SUBJECT_TIPS[k]
    return SUBJECT_TIPS["default"]

# ─────────────────────────────────────────
#  STUDY PLAN GENERATOR  (priority-weighted)
# ─────────────────────────────────────────
def generate_plan(subjects, hours, priorities=None):
    subjects_list = [s.strip() for s in subjects.split(",") if s.strip()]
    if not subjects_list:
        return {}
    weight_map = {"high": 3, "medium": 2, "low": 1}
    weights = []
    for sub in subjects_list:
        p = "medium"
        if priorities:
            p = priorities.get(sub.lower(), "medium")
        weights.append(weight_map.get(p, 2))
    total_w = sum(weights)
    plan = {}
    for i, sub in enumerate(subjects_list):
        plan[sub] = round((weights[i] / total_w) * hours, 1)
    return plan

# ─────────────────────────────────────────
#  PDF GENERATOR
# ─────────────────────────────────────────
def create_pdf(plan, name):
    os.makedirs("static", exist_ok=True)
    path = "static/study_plan.pdf"
    doc = SimpleDocTemplate(path, pagesize=letter,
                            rightMargin=inch, leftMargin=inch,
                            topMargin=inch, bottomMargin=inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('T', parent=styles['Title'],
                                 fontSize=22, textColor=colors.HexColor("#1a237e"), spaceAfter=6)
    sub_style   = ParagraphStyle('S', parent=styles['Normal'],
                                 fontSize=11, textColor=colors.HexColor("#555555"), spaceAfter=16)
    tip_style   = ParagraphStyle('Tip', parent=styles['Normal'],
                                 fontSize=9, textColor=colors.HexColor("#2e7d32"), leftIndent=10)
    elements = []
    elements.append(Paragraph("Smart Study Plan", title_style))
    elements.append(Paragraph(
        f"Prepared for: <b>{name}</b>  |  Date: {datetime.now().strftime('%d %B %Y')}", sub_style))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a237e")))
    elements.append(Spacer(1, 14))
    total = sum(plan.values())
    elements.append(Paragraph(
        f"<b>Total Study Hours:</b> {total}h across {len(plan)} subjects", styles['Normal']))
    elements.append(Spacer(1, 12))
    data = [["#", "Subject", "Hours", "Study Tips"]]
    for i, (sub, hr) in enumerate(plan.items(), 1):
        tips = get_tips(sub)
        data.append([str(i), sub, f"{hr}h", " • ".join(tips[:2])])
    col_widths = [0.4*inch, 1.5*inch, 0.8*inch, 3.5*inch]
    table = Table(data, colWidths=col_widths)
    table.setStyle(TableStyle([
        ('BACKGROUND',     (0, 0), (-1, 0), colors.HexColor("#1a237e")),
        ('TEXTCOLOR',      (0, 0), (-1, 0), colors.white),
        ('FONTNAME',       (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',       (0, 0), (-1, 0), 11),
        ('ALIGN',          (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN',          (3, 1), (3, -1), 'LEFT'),
        ('VALIGN',         (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#e8eaf6"), colors.white]),
        ('GRID',           (0, 0), (-1, -1), 0.5, colors.HexColor("#9fa8da")),
        ('TOPPADDING',     (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING',  (0, 0), (-1, -1), 8),
        ('LEFTPADDING',    (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph("<b>Detailed Tips Per Subject</b>", styles['Heading2']))
    elements.append(Spacer(1, 8))
    for sub in plan:
        elements.append(Paragraph(f"<b>{sub}</b>", styles['Heading3']))
        for tip in get_tips(sub):
            elements.append(Paragraph(f"- {tip}", tip_style))
        elements.append(Spacer(1, 6))
    elements.append(Spacer(1, 20))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    elements.append(Paragraph(
        "Generated by Smart Study Planner  |  Stay consistent, stay focused!",
        ParagraphStyle('Footer', parent=styles['Normal'],
                       fontSize=8, textColor=colors.grey, alignment=1)))
    doc.build(elements)
    return path

# ─────────────────────────────────────────
#  CHATBOT
# ─────────────────────────────────────────
CHATBOT_DATA = {
    "python":     ["Python ek powerful language hai. Daily practice karo.",
                   "Python mein projects banao — web, AI, automation sab possible hai."],
    "math":       ["Math mein daily 10 problems solve karo.",
                   "Concepts samjho, formulas baad mein yaad ho jaate hain."],
    "physics":    ["Physics mein diagrams banao aur real life se relate karo.",
                   "Numericals daily practice karo."],
    "chemistry":  ["Periodic table yaad karo step by step.",
                   "Equations balance karna practice karo."],
    "english":    ["Roz newspaper padho aur 5 naye words seekho.",
                   "Essay likhne ki practice karo."],
    "biology":    ["Diagrams banao aur body functions se relate karo.",
                   "Color coding se notes banao."],
    "history":    ["Timeline banao events ki.", "Story ki tarah padho — yaad rehta hai."],
    "study":      ["Consistency hi success ki chaabi hai.",
                   "Pomodoro try karo: 25 min study, 5 min break."],
    "exam":       ["Previous year papers zaroor solve karo.",
                   "Important topics revise karo aur notes banao."],
    "time":       ["Time table banao aur usse follow karo.",
                   "Subah padhna zyada effective hota hai."],
    "motivation": ["Har din ek step aage badho.",
                   "Bade goals ko chhote tasks mein todo karo."],
    "stress":     ["Deep breathing karo. 5 min break lo.",
                   "Exercise aur neend zaroor lo — brain ke liye zaroori hai."],
    "notes":      ["Short notes banao, bullet points use karo.",
                   "Mind maps se concepts yaad rehte hain."],
    "timer":      ["Study timer use karo — 25 min focus, 5 min break.",
                   "Timer se concentration improve hoti hai!"],
    "pomodoro":   ["Pomodoro = 25 min study + 5 min break. 4 rounds ke baad 15 min break.",
                   "Pomodoro technique productivity ke liye best hai!"],
    "hello":      ["Hello! Kaise help kar sakta hoon?", "Hi! Study ke liye ready ho?"],
    "thanks":     ["Welcome! Mehnat karte raho!", "Koi baat nahi! All the best!"],
}

def chatbot_response(question):
    q = question.lower()
    for key, replies in CHATBOT_DATA.items():
        if key in q:
            return random.choice(replies)
    return "Mujhe abhi yeh topic nahi pata. Study, exam, timer, ya kisi subject ke baare mein pucho!"

# ─────────────────────────────────────────
#  DB HELPERS
# ─────────────────────────────────────────
def get_last():
    conn = sqlite3.connect("database.db")
    cur  = conn.cursor()
    cur.execute("SELECT name, subjects, hours FROM users ORDER BY id DESC LIMIT 1")
    data = cur.fetchone()
    conn.close()
    return data

def get_all_history():
    conn = sqlite3.connect("database.db")
    cur  = conn.cursor()
    cur.execute("SELECT id, name, subjects, hours, created_at FROM users ORDER BY id DESC")
    data = cur.fetchall()
    conn.close()
    return data

# ─────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────
@app.route("/", methods=["GET", "POST"])
def home():
    plan = None
    chat = None
    pdf  = None
    last = get_last()

    if request.method == "POST":

        if "generate" in request.form:
            name     = request.form.get("name", "").strip()
            subjects = request.form.get("subjects", "").strip()
            hours    = request.form.get("hours", "").strip()
            if not name or not subjects or not hours:
                flash("Please fill all fields!", "error")
            else:
                try:
                    h = int(hours)
                    if h <= 0:
                        flash("Hours must be greater than 0!", "error")
                    else:
                        subs = [s.strip() for s in subjects.split(",") if s.strip()]
                        priorities = {
                            s.lower(): request.form.get(
                                f"priority_{s.lower().replace(' ', '_')}", "medium")
                            for s in subs
                        }
                        plan = generate_plan(subjects, h, priorities)
                        pdf  = create_pdf(plan, name)
                        conn = sqlite3.connect("database.db")
                        cur  = conn.cursor()
                        cur.execute(
                            "INSERT INTO users (name, subjects, hours, created_at) VALUES (?,?,?,?)",
                            (name, subjects, h, datetime.now().strftime("%d %b %Y %H:%M"))
                        )
                        conn.commit()
                        conn.close()
                        flash(f"Study plan generated for {name}!", "success")
                except ValueError:
                    flash("Please enter a valid number for hours!", "error")

        elif "ask" in request.form:
            q = request.form.get("question", "").strip()
            if q:
                chat = chatbot_response(q)
            else:
                flash("Please type a question!", "error")

        elif "log_streak" in request.form:
            sname  = request.form.get("streak_name", "").strip()
            shours = request.form.get("streak_hours", "").strip()
            if sname and shours:
                try:
                    conn = sqlite3.connect("database.db")
                    cur  = conn.cursor()
                    cur.execute(
                        "INSERT INTO streaks (name, date, hours_studied) VALUES (?,?,?)",
                        (sname, datetime.now().strftime("%Y-%m-%d"), float(shours))
                    )
                    conn.commit()
                    conn.close()
                    flash(f"Streak logged for {sname}!", "success")
                except Exception:
                    flash("Error logging streak.", "error")

    return render_template("index.html", plan=plan, chat=chat, last=last, pdf=pdf)


@app.route("/history")
def history():
    return render_template("history.html", history=get_all_history())


@app.route("/delete/<int:uid>", methods=["POST"])
def delete_entry(uid):
    conn = sqlite3.connect("database.db")
    cur  = conn.cursor()
    cur.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    flash("Entry deleted.", "info")
    return redirect(url_for("history"))


if __name__ == "__main__":
    app.run(debug=True)
