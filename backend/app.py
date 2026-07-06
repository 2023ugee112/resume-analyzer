from flask import Flask, request, jsonify
from flask_cors import CORS
import pdfplumber
from docx import Document
from werkzeug.utils import secure_filename
import os
import traceback
import requests

app = Flask(__name__)
CORS(app)

# 🔥 PUT YOUR OPENROUTER API KEY HERE
API_KEY = "YOUR_API_KEY"

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(path):
    text = ""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    return text


def extract_text_from_docx(path):
    doc = Document(path)
    return "\n".join([p.text for p in doc.paragraphs])


@app.route("/analyze", methods=["POST"])
def analyze():
    try:
        print("API HIT")

        if "resume" not in request.files:
            return jsonify({"error": "No resume file"}), 400

        file = request.files["resume"]
        job_description = request.form.get("jobDescription", "")

        if not job_description:
            return jsonify({"error": "No job description"}), 400

        if file.filename == "":
            return jsonify({"error": "No file selected"}), 400

        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid file type"}), 400

        filename = secure_filename(file.filename)
        path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(path)

        # Extract text
        if filename.endswith(".pdf"):
            resume_text = extract_text_from_pdf(path)
        else:
            resume_text = extract_text_from_docx(path)

        os.remove(path)

        # Prompt
        prompt = f"""
You are an ATS (Applicant Tracking System).

Analyze the resume against the job description and give:

1. ATS Score (out of 100)
2. Missing Skills
3. Strengths
4. Improvements

Resume:
{resume_text}

Job Description:
{job_description}
"""

        # OpenRouter API call
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }

        data = {
            "model": "meta-llama/llama-3-8b-instruct",
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }

        res = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=data
        )

        result = res.json()
        print("API RESPONSE:", result)  # 🔍 debug

        # Safe response handling
        if "choices" in result:
            analysis = result["choices"][0]["message"]["content"]
            return jsonify({"analysis": analysis})
        else:
            return jsonify({"error": result})

    except Exception as e:
        print(traceback.format_exc())
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("🚀 Starting Flask server...")
    app.run(debug=True)