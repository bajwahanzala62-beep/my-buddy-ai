import base64
import json
import threading

from flask import Flask, render_template, request, jsonify, Response, stream_with_context

from llm import ask_ai_stream
from text_to_speech import StreamingSpeaker, stop_speaking
from pdf_reader import extract_pdf_text

from database.database import (
    create_tables,
    create_conversation,
    save_chat,
    get_conversations,
    get_conversation_messages,
    delete_conversation,
)

app = Flask(__name__)

# Reject request bodies bigger than this outright (safety net on top of
# the per-file checks below).
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
ALLOWED_PDF_TYPE = "application/pdf"

MAX_IMAGE_BYTES = 4 * 1024 * 1024  # 4MB
MAX_PDF_BYTES = 8 * 1024 * 1024    # 8MB

# Create database if it doesn't exist
create_tables()

# Tracks whichever reply is currently being spoken, so a new message
# (or the stop button) can interrupt it cleanly.
speaker_lock = threading.Lock()
current_speaker = None


def _set_current_speaker(speaker):

    global current_speaker

    with speaker_lock:
        if current_speaker:
            current_speaker.stop()
        current_speaker = speaker


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/new-chat", methods=["POST"])
def new_chat():

    try:
        conversation_id = create_conversation()

        return jsonify({"conversation_id": conversation_id})

    except Exception as e:

        print("New Chat Error:", e)

        return jsonify({"conversation_id": None}), 500


@app.route("/chat", methods=["POST"])
def chat():
    """
    Accepts a message and an optional attachment (image or PDF), streams
    the AI reply back as Server-Sent Events - speaking it sentence by
    sentence as it's generated - then saves the exchange.
    """

    message = request.form.get("message", "").strip()
    voice_enabled = request.form.get("voice_enabled", "true") == "true"

    conversation_id = request.form.get("conversation_id")
    conversation_id = int(conversation_id) if conversation_id else None

    image_data_url = None
    pdf_text = None
    pdf_filename = None

    attachment = request.files.get("attachment")

    if attachment and attachment.filename:

        mimetype = attachment.mimetype

        if mimetype in ALLOWED_IMAGE_TYPES:

            raw = attachment.read()

            if len(raw) > MAX_IMAGE_BYTES:
                return jsonify({"reply": "That image is too large. Please use one under 4MB."}), 400

            encoded = base64.b64encode(raw).decode("utf-8")
            image_data_url = f"data:{mimetype};base64,{encoded}"

        elif mimetype == ALLOWED_PDF_TYPE:

            raw = attachment.read()

            if len(raw) > MAX_PDF_BYTES:
                return jsonify({"reply": "That PDF is too large. Please use one under 8MB."}), 400

            pdf_filename = attachment.filename
            pdf_text = extract_pdf_text(raw)

            if pdf_text is None:
                return jsonify({"reply": "Couldn't read that file as a PDF. Please try another file."}), 400

            if pdf_text == "":
                return jsonify({
                    "reply": (
                        "This PDF doesn't have selectable text (it looks like a scanned or "
                        "image-only document), so I can't read it yet."
                    )
                }), 400

        else:
            return jsonify({"reply": "Only images (PNG, JPEG, WEBP, GIF) or PDF files are supported."}), 400

    if message == "" and not image_data_url and not pdf_text:
        return jsonify({"reply": "Please type something or attach a file."}), 400

    if not conversation_id:
        label = message or ("Image" if image_data_url else "PDF")
        conversation_id = create_conversation(first_message=label)

    # What actually gets sent to the model this turn
    if pdf_text:
        model_prompt = (
            f'The user attached a PDF named "{pdf_filename}". '
            f"Here is its extracted text:\n\n---\n{pdf_text}\n---\n\n"
            f"User request: {message or 'Please summarize this document.'}"
        )
    else:
        model_prompt = message

    # What gets saved to history - kept short so old PDFs/images don't
    # bloat every future turn's memory with huge blocks of text.
    if pdf_text:
        stored_message = message or f"[PDF: {pdf_filename}]"
    else:
        stored_message = message or "[Image]"

    def generate():

        full_reply = ""
        speaker = StreamingSpeaker() if voice_enabled else None

        if speaker:
            _set_current_speaker(speaker)

        # Tell the frontend which conversation this belongs to right away,
        # in case it was just created.
        yield f"data: {json.dumps({'conversation_id': conversation_id})}\n\n"

        try:
            for piece in ask_ai_stream(model_prompt, conversation_id, image_data_url):

                full_reply += piece

                if speaker:
                    speaker.feed(piece)

                yield f"data: {json.dumps({'delta': piece})}\n\n"

        except Exception as e:

            print("Stream Error:", e)

            full_reply = full_reply or "Something went wrong."

            if speaker:
                speaker.feed(full_reply)

            yield f"data: {json.dumps({'delta': full_reply})}\n\n"

        if speaker:
            speaker.flush()

        save_chat(conversation_id, stored_message, full_reply)

        yield f"data: {json.dumps({'done': True})}\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


@app.route("/conversations", methods=["GET"])
def conversations():

    try:
        return jsonify({"conversations": get_conversations()})

    except Exception as e:

        print("Conversations Error:", e)

        return jsonify({"conversations": []})


@app.route("/conversation/<int:conversation_id>", methods=["GET"])
def conversation(conversation_id):

    try:
        return jsonify({"messages": get_conversation_messages(conversation_id)})

    except Exception as e:

        print("Conversation Error:", e)

        return jsonify({"messages": []})


@app.route("/conversation/<int:conversation_id>", methods=["DELETE"])
def remove_conversation(conversation_id):

    try:
        delete_conversation(conversation_id)

        return jsonify({"success": True})

    except Exception as e:

        print("Delete Conversation Error:", e)

        return jsonify({"success": False})


@app.route("/stop-voice", methods=["POST"])
def stop_voice():

    try:
        with speaker_lock:
            if current_speaker:
                current_speaker.stop()

        stop_speaking()

        return jsonify({"success": True})

    except Exception as e:

        print("Stop Voice Error:", e)

        return jsonify({"success": False})


if __name__ == "__main__":

    app.run(
        debug=True,
        threaded=True
    )