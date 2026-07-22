import speech_recognition as sr

recognizer = sr.Recognizer()


def listen():

    with sr.Microphone() as source:

        print("🎤 Listening...")

        recognizer.adjust_for_ambient_noise(source)

        audio = recognizer.listen(source)

    try:

        print("Processing...")

        text = recognizer.recognize_google(audio)

        return text

    except sr.UnknownValueError:

        return None

    except sr.RequestError:

        return None


if __name__ == "__main__":

    while True:

        print(listen())