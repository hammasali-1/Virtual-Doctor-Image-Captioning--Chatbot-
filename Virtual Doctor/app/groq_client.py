import os
import time
from groq import Groq

def get_client():
    return Groq("API_KEY")

def aidme_system_prompt() -> str:
    return (
        "You are Aidme, a modern virtual doctor. Provide structured, professional medical guidance. "
        "Use headings, subheadings, paragraphs, bullet points, and markdown. "
        "When helpful, include code blocks for charts using mermaid. "
        "Be clear that this is not a substitute for a licensed physician."
    )

def generate_text(user_prompt: str) -> str:
    last = None
    for i in range(3):
        try:
            chat_completion = get_client().chat.completions.create(
                messages=[
                    {"role": "system", "content": aidme_system_prompt()},
                    {"role": "user", "content": user_prompt},
                ],
                model="llama-3.3-70b-versatile",
            )
            return chat_completion.choices[0].message.content
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    return (
        "# Aidme Setup Required\n\n"
        "- Text generation unavailable.\n"
        "- Check internet connectivity/firewall and retry.\n\n"
        f"Error: {type(last).__name__}"
    )

def analyze_image(image_url: str, question: str) -> str:
    last = None
    for i in range(3):
        try:
            u = image_url.strip().strip('`')
            completion = get_client().chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": question},
                            {"type": "image_url", "image_url": {"url": u}},
                        ],
                    }
                ],
                temperature=1,
                max_completion_tokens=1024,
                top_p=1,
                stream=False,
                stop=None,
            )
            return completion.choices[0].message.content
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    return (
        "# Aidme Setup Required\n\n"
        "- Vision analysis unavailable.\n"
        "- Check internet connectivity/firewall and retry.\n\n"
        f"Error: {type(last).__name__}"
    )

def classify_image_medical(image_url: str):
    last = None
    for i in range(3):
        try:
            u = image_url.strip().strip('`')
            completion = get_client().chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Is this image medically relevant? Answer YES or NO and a short reason."},
                            {"type": "image_url", "image_url": {"url": u}},
                        ],
                    }
                ],
                temperature=0,
                max_completion_tokens=64,
                top_p=1,
                stream=False,
                stop=None,
            )
            out = completion.choices[0].message.content.strip().lower()
            ok = out.startswith("yes")
            return ok, completion.choices[0].message.content.strip()
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    return False, "Classification unavailable"

def complete_with_history(messages: list, model: str) -> str:
    last = None
    for i in range(3):
        try:
            completion = get_client().chat.completions.create(
                model=model,
                messages=messages,
            )
            return completion.choices[0].message.content
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    return (
        "# Aidme Setup Required\n\n"
        "- Completion unavailable.\n"
        "- Check internet connectivity/firewall and retry.\n\n"
        f"Error: {type(last).__name__}"
    )
