from dotenv import load_dotenv

load_dotenv()

import os
import anthropic

import websocket
import json
import re

from enum import Enum, auto
import math
import requests


# expr = "Math.floor((7 * 3 + 2) / 5)".lower()
# result = eval(expr, {"math": math, "__builtins__": {}})  # 20
# print(result)


URL = "wss://neonhealth.software/agent-puzzle/challenge"
CODE = "6f018972dc29ada2"
RESUME = {
    "education": [
        {
            "school": "Hamilton College",
            "degree": "Bachelor of Science in Computer Science and Mathematics and Statistics",
            "highlights": [
                "QuestBridge Match: Selected through a national program for a full scholarship based on academic merit.",
                "Relevant coursework: Computer Networks, Deep Learning, Computer Organization, Machine Learning, Artificial Intelligence, Data Structures and Algorithms (C++), Electronics, Graph Theory, Number Theory, Statistics, Physics",
            ],
        }
    ],
    "experience": [
        {
            "title": "Software Engineer",
            "company": "Clinical Trials Startup",
            "highlights": [
                "Architected a full-stack Chrome browser extension to automate clinical trial data entry end-to-end.",
                "Leveraged LLMs to dynamically analyze the DOM structure of any website, extracting and semantically interpreting form inputs and questions with no hardcoded logic.",
                "Built a Node.js caching backend that stored previously parsed website form structures, eliminating redundant LLM calls.",
                "Developed an intelligent answer-matching system that queried a structured response database, contextually assigned answers to form fields, and automatically modified responses to fit specific question requirements.",
                "Built the extension frontend in React, delivering a seamless UI with a one-click trigger that instantly automated the entire data entry process.",
                "Eliminated hours of manual data entry per trial submission, replacing a complex multi-step process with a single click.",
            ],
        },
        {
            "title": "Cybersecurity",
            "company": "JetBlue",
            "highlights": [
                "Collaborated with Eric Olsen (Cybersecurity Director, JetBlue) to design and deliver a domain monitoring and vulnerability assessment platform.",
                "Led the full product lifecycle, from requirements gathering and architecture design to deployment and performance optimization.",
                "Built and deployed the application using tools such as Subfinder, Amass, and CI/CD pipelines, simulating attacker reconnaissance to identify potential exposure points in corporate domains.",
                "Implemented automated domain scans, data visualization dashboards, and notification alerts.",
                "Integrated Stripe payments, user authentication (Google OAuth), and HTTPS encryption.",
            ],
        },
        {
            "title": "Finance and Marketing",
            "company": "Aflac",
            "highlights": [
                "Leveraged SQL, Tableau, Excel, and Bash to clean, organize, and analyze data from 10,000+ policyholders.",
                "Built and automated interactive dashboards and data visualizations in Tableau to track profitability, risk exposure, and customer behavior.",
                "Performed financial modeling and risk assessments to support underwriting decisions.",
                "Managed a portfolio of 10+ high-value clients.",
                "Earned two New York Health Insurance Agent Licenses (Life, Accident & Health) — License #1739818.",
            ],
        },
    ],
    "projects": [
        {
            "title": "Data Visualization of Brain Proteins",
            "organization": "Human Protein Atlas",
            "highlights": [
                "Analyzed spatial transcriptomics data to identify protein expression patterns associated with neurodegenerative diseases using Python, NumPy, Pandas, cKDTree, and MATLAB.",
                "Developed advanced 2D and 3D visualization pipelines in ImageJ to map protein distributions and highlight abnormalities in brain tissue samples.",
                "Optimized computational workflows by implementing multithreading with the Python concurrent library, reducing processing time by 70%.",
                "Collaborated with cross-functional research teams to translate biological imaging data into quantitative insights.",
            ],
        }
    ],
}
HEADERS = {"User-Agent": ""}


class RESPONSE_TYPE(Enum):
    DIGITS = auto()
    TEXT = auto()


class Agent:
    def __init__(self):
        self.ws = websocket.WebSocketApp(URL, on_message=self.on_message)
        self.llm = anthropic.Anthropic(api_key=os.getenv("key"))
        self.stage = 1
        self.questions = []
        self.answers = []
        self.ws.run_forever()

    def on_message(self, ws, transmission):
        msg = self.parse(transmission)
        print(msg, end="\n===\n")

        if self.stage == 1:
            self.stage_1(msg)
            self.stage += 1
        elif self.stage == 2:
            self.stage_2(msg)
            self.stage += 1
        else:
            self.stage_3(msg)

    def parse(self, transmission):
        obj = json.loads(transmission)
        fragments = obj["message"]
        sorted_fragments = sorted(fragments, key=lambda e: e["timestamp"])
        msg = " ".join([e["word"] for e in sorted_fragments]).lower()
        return msg

    def stage_1(self, msg):
        freq = [int(e) for e in re.findall(r"\d+", msg)][0]
        self.respond(RESPONSE_TYPE.DIGITS, freq)

    def stage_2(self, msg):
        self.respond(RESPONSE_TYPE.DIGITS, f"{CODE}#")

    def stage_3(self, msg):
        if "wikipedia" in msg:
            i = [int(e) for e in re.findall(r"\d+", msg)][0] - 1
            title = msg.split("'")[1]
            url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
            result = requests.get(url, headers=HEADERS).json()["extract"].split()[i]

            self.respond(RESPONSE_TYPE.TEXT, result)

        elif "project" in msg or "resume" in msg:
            result = self.call_llm(
                256,
                f"""Use the context below to answer the question.
Rules:
- Answer only based on the context provided
- Be professional and formal in tone
- Respond in exactly 1 sentence

Context: {str(RESUME)}

Question: {msg}""",
            )

            self.respond(RESPONSE_TYPE.TEXT, result, True)
            self.questions.append(msg)

        elif "verification" in msg:
            target = msg.split(".")[1]
            print(
                f"""Given the list of questions below, find which one is most semantically similar or likely corresponds to the target question.
Consider meaning, intent, and context — not just exact wording.
Return only the index number (0-based), nothing else.

Questions: {self.questions}

Target: {target}"""
            )
            i_question = self.call_llm(
                100,
                f"""Given the list of questions below, find which one is most semantically similar or likely corresponds to the target question.
Consider meaning, intent, and context — not just exact wording.
Return only the index number (0-based), nothing else.

Questions: {self.questions}

Target: {target}""",
            )

            i_question = int(i_question)
            i_word = [int(e) for e in re.findall(r"\d+", msg)][0] - 1

            print(i_question, i_word)

            result = self.answers[i_question].split()[i_word]
            self.respond(RESPONSE_TYPE.TEXT, result)

        else:
            expr = self.call_llm(
                100,
                f"""Extract only the math expression from the text below. 
Return only the raw expression, nothing else, no explanation.

Text: {msg}""",
            )
            result = str(eval(expr, {"math": math, "__builtins__": {}}))
            if "pound" in msg:
                result += "#"
            self.respond(RESPONSE_TYPE.DIGITS, result)

        pass

    def respond(self, t, val, save=False):
        if t == RESPONSE_TYPE.DIGITS:
            obj = {"type": "enter_digits", "digits": str(val)}
        elif t == RESPONSE_TYPE.TEXT:
            obj = {"type": "speak_text", "text": str(val)}
        s = json.dumps(obj)
        print(s, end="\n===\n")
        self.ws.send(s)

        if save:
            self.answers.append(val)

    def call_llm(self, tokens, msg):
        response = self.llm.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=tokens,
            messages=[{"role": "user", "content": msg}],
        )
        return response.content[0].text[:220]


Agent()
