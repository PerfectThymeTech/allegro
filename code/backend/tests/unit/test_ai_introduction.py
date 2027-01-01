import pytest

from caller_runtime.domain import ai_introduction as intro


@pytest.mark.parametrize(
    "text",
    [
        "Hi, this is Allegro, your digital assistant. How can I help?",
        "I'm your AI assistant.",
        "I\u2019m an AI and can help with orders.",
        "You are talking to an automated assistant.",
        "I'm Allegro, the chatbot of Contoso.",
        "your virtual concierge assistant",
        "your AI-powered assistant",
        "No problem, I'm a bot.",
        "I'm an artificial intelligence.",
        "Ich bin Ihr KI-Assistent.",
        "Ich bin eine KI.",
        "Ich bin ein KI-System.",
        "Sie sprechen mit unserem digitalen Assistenten.",
        "Hier ist Ihre virtuelle Assistentin.",
        "Ich bin Ihr digitaler Telefonassistent.",
        "Je suis votre assistant num\u00e9rique.",
        "Bonjour, je suis une IA.",
        "Soy su asistente virtual.",
        "Sono il suo assistente digitale.",
        "Ik ben uw digitale assistent.",
        "Jestem Twoim wirtualnym asystentem.",
        "Jestem asystentem AI.",
        "v\u00e1\u0161 digit\u00e1ln\u00ed asistent",
        "din AI-assistent",
        "your chatbot for orders",
        "I'm an AI for orders.",
        "Ich bin Ihr Chatbot f\u00fcr Bestellungen.",
        "Ich bin eine KI f\u00fcr Bestellungen.",
        "Je suis votre chatbot pour les commandes.",
        "Soy su chatbot para pedidos.",
        "Sono il suo chatbot per gli ordini.",
        "Ik ben uw chatbot voor bestellingen.",
        "Jestem botem dla klient\u00f3w.",
        "You're connected to our digital assistant.",
        "I'm your digital assistant and can connect you to an expert.",
        "I look forward to being your digital assistant.",
        "Ich bin eine KI und kann Sie mit einem Menschen verbinden.",
        "Sie sprechen mit einer KI und ich kann Sie weiterleiten.",
        "Sie sind mit unserem digitalen Assistenten verbunden.",
    ],
)
def test_clear_words_for_a_machine_say_it(text):
    assert intro.says_ai(text)


@pytest.mark.parametrize(
    "text",
    [
        "Hello and welcome! How can I help you today?",
        "I can explain AI products.",
        "Welcome to Contoso AI Solutions.",
        "I'm Allegro, your assistant.",
        "Ich bin Ihr Assistent.",
        "We repair digital assistants.",
        "We repair your digital assistant.",
        "Wir reparieren digitale Assistenten.",
        "Your assistant automatically finds your order.",
        "Your assistant for digital services.",
        "I'm not a bot.",
        "Ich bin kein Roboter.",
        "Je ne suis pas un robot.",
        "J'ai votre commande.",
        "Je suis votre assistant.",
        "Soy su asistente.",
        "Sono ai suoi ordini.",
        "Ik ben uw assistent.",
        "Jestem Twoim asystentem.",
        "your friendly helper",
        "I can reset your chatbot password.",
        "Ich habe Ihr Chatbot Passwort.",
        "We have your robot parts.",
        "I'm not a bot for orders.",
        "your chatbot format",
        # Passing somebody on to another AI.
        "I can connect you to an AI for billing.",
        "I can connect you with our digital assistant.",
        "I'll transfer your call to one of our digital assistants.",
        "I can forward your request to our AI assistant.",
        "I'll hand you over to our chatbot.",
        "I can pass your question on to a bot.",
        "I'll put you through to our virtual assistant.",
        "You will be connected to our digital assistant.",
        "Ich verbinde Sie gerne mit unserem digitalen Assistenten.",
        "Ich kann Sie mit einer KI f\u00fcr Rechnungen verbinden.",
        "Ich leite Sie an eine KI weiter.",
        "Ich kann Sie an unseren Chatbot weiterleiten.",
        "Ich gebe Ihre Frage an unseren digitalen Assistenten weiter.",
        "Ich \u00fcbergebe Sie an eine KI f\u00fcr Rechnungen.",
        "Sie werden mit unserem digitalen Assistenten verbunden.",
    ],
)
def test_names_products_and_other_assistants_do_not_say_it(text):
    assert not intro.says_ai(text)


EN, DE = "I'm your digital assistant", "ich bin Ihr digitaler Assistent"
GREETINGS = [
    # Marked by the model: only the marks go.
    ("Hi, this is Allegro, \u27e6your digital assistant\u27e7. How can I help?", None, None),
    ("Guten Tag, \u27e6ich bin Ihr digitaler Assistent\u27e7. Wie kann ich helfen?", None, None),
    (
        "Dobr\u00fd den, \u27e6jsem v\u00e1\u0161 "
        "po\u010d\u00edta\u010d\u27e7. Co si p\u0159ejete?",
        None,
        None,
    ),
    # Not marked, but it says it.
    ("Hello, I'm the chatbot of Contoso. How can I help?", None, None),
    ("Hallo, hier ist Ihr KI-Assistent. Wie kann ich helfen?", None, None),
    (
        "Dobr\u00fd den, jsem v\u00e1\u0161 digit\u00e1ln\u00ed asistent. Co si p\u0159ejete?",
        None,
        None,
    ),
    # Missing.
    (
        "Hello and welcome! How can I help you today?",
        None,
        f"Hello and welcome, {EN}! How can I help you today?",
    ),
    (
        "Guten Tag. Wie kann ich Ihnen helfen?",
        None,
        f"Guten Tag, {DE}. Wie kann ich Ihnen helfen?",
    ),
    ("Dobr\u00fd den! Co si p\u0159ejete?", None, f"Dobr\u00fd den, {EN}! Co si p\u0159ejete?"),
    ("Hello, how can I help you?", None, f"Hello, {EN}. How can I help you?"),
    ("How can I help you?", None, f"{EN}. How can I help you?"),
    (
        "Wie kann ich Ihnen helfen?",
        None,
        "Ich bin Ihr digitaler Assistent. Wie kann ich Ihnen helfen?",
    ),
    (
        "Welcome to our big day. How can I help you?",
        None,
        f"Welcome to our big day, {EN}. How can I help you?",
    ),
    (
        "Welcome to St. Mary's clinic! How can I help you?",
        None,
        f"Welcome to St. Mary's clinic, {EN}! How can I help you?",
    ),
    ("Bienvenue ! Que puis-je faire ?", None, f"Bienvenue, {EN} ! Que puis-je faire ?"),
    ("Hello and welcome", None, f"Hello and welcome, {EN}"),
    ("# Welcome\n\nHow can I help you?", None, f"# Welcome, {EN}\n\nHow can I help you?"),
    # A marked text that doesn't say it in a known language.
    (
        "Hello, I'm \u27e6your friendly helper\u27e7. How can I help?",
        None,
        f"Hello, I'm your friendly helper, {EN}. How can I help?",
    ),
    # A product with "bot" in its name doesn't say it.
    (
        "Welcome to Contoso. I can reset your chatbot password.",
        None,
        f"Welcome to Contoso, {EN}. I can reset your chatbot password.",
    ),
    # Another AI doesn't say it either.
    (
        "Hello! I can connect you to an AI for billing.",
        None,
        f"Hello, {EN}! I can connect you to an AI for billing.",
    ),
    (
        "Hallo! Ich kann Sie mit einer KI f\u00fcr Rechnungen verbinden.",
        None,
        f"Hallo, {DE}! Ich kann Sie mit einer KI f\u00fcr Rechnungen verbinden.",
    ),
    # Own words.
    ("Hello! How can I help you?", "your chatbot", "Hello, I'm your chatbot! How can I help you?"),
    (
        "Hallo! Wie kann ich helfen?",
        "Ihr KI-Helfer",
        "Hallo, ich bin Ihr KI-Helfer! Wie kann ich helfen?",
    ),
    (
        "Dobr\u00fd den! Co si p\u0159ejete?",
        "v\u00e1\u0161 digit\u00e1ln\u00ed asistent",
        "Dobr\u00fd den, v\u00e1\u0161 digit\u00e1ln\u00ed asistent! Co si p\u0159ejete?",
    ),
    ("Hello! How can I help?", "I'm a bot", "Hello, I'm a bot! How can I help?"),
    ("Hello! How can I help?", "your friendly helper", f"Hello, {EN}! How can I help?"),
    (
        "Hello! How can I help you?",
        "your chatbot for orders",
        "Hello, I'm your chatbot for orders! How can I help you?",
    ),
    # Own words in the other supported language: the default words in the greeting's language.
    ("Hallo! Wie kann ich helfen?", "your chatbot", f"Hallo, {DE}! Wie kann ich helfen?"),
    ("Hallo! Wie kann ich helfen?", "I'm a bot", f"Hallo, {DE}! Wie kann ich helfen?"),
    ("Hello! How can I help you?", "Ihr KI-Helfer", f"Hello, {EN}! How can I help you?"),
    ("Hallo! Wie kann ich helfen?", "a virtual assistant", f"Hallo, {DE}! Wie kann ich helfen?"),
    ("Hallo! Wie kann ich helfen?", "an AI", f"Hallo, {DE}! Wie kann ich helfen?"),
    (
        "Hallo! Wie kann ich helfen?",
        "a friendly voice chatbot of Contoso",
        f"Hallo, {DE}! Wie kann ich helfen?",
    ),
    (
        "Hello! How can I help you?",
        "ein virtueller Assistent",
        f"Hello, {EN}! How can I help you?",
    ),
    ("Hello! How can I help you?", "eine KI", f"Hello, {EN}! How can I help you?"),
    # The same short words in their own language stay.
    (
        "Hello! How can I help you?",
        "a virtual assistant",
        "Hello, I'm a virtual assistant! How can I help you?",
    ),
    (
        "Hallo! Wie kann ich helfen?",
        "ein virtueller Assistent",
        "Hallo, ich bin ein virtueller Assistent! Wie kann ich helfen?",
    ),
]


@pytest.mark.parametrize(("text", "own", "expected"), GREETINGS)
def test_a_greeting_says_it_once_without_marks(text, own, expected):
    result = intro.complete_greeting(text, own)
    assert result == (intro.without_marks(text) if expected is None else expected)
    # A completed greeting stays as it is.
    assert intro.complete_greeting(result, own) == result or intro.language(text) == "unclear"


ANSWERS = [
    (
        "\u27e6I'm your digital assistant\u27e7, and your order ships tomorrow. Anything else?",
        "I'm your digital assistant, and your order ships tomorrow. Anything else?",
    ),
    (
        "Hello! I'm your AI assistant. Your order ships tomorrow.",
        "Hello! I'm your AI assistant. Your order ships tomorrow.",
    ),
    (
        "Your order ships tomorrow. Anything else?",
        f"{EN} \u2013 Your order ships tomorrow. Anything else?",
    ),
    (
        "Ihre Bestellung kommt heute bei Ihnen an.",
        "Ich bin Ihr digitaler Assistent \u2013 Ihre Bestellung kommt heute bei Ihnen an.",
    ),
    (
        "\u27e6Jsem v\u00e1\u0161 po\u010d\u00edta\u010d\u27e7, "
        "objedn\u00e1vka doraz\u00ed z\u00edtra.",
        "Jsem v\u00e1\u0161 po\u010d\u00edta\u010d, objedn\u00e1vka doraz\u00ed z\u00edtra.",
    ),
    ("- Order 1\n- Order 2", f"{EN}.\n\n- Order 1\n- Order 2"),
    ("| Order | State |\n| --- | --- |\n", f"{EN}.\n\n| Order | State |\n| --- | --- |\n"),
    (
        "\u27e6Your order ships tomorrow. Anything else?",
        f"{EN} \u2013 Your order ships tomorrow. Anything else?",
    ),
    ("word " * 100, f"{EN} \u2013 " + "word " * 100),
    ("", ""),
    ("  \n", ""),
]


@pytest.mark.parametrize("size", [1, 3, 7, 500])
@pytest.mark.parametrize(("text", "expected"), ANSWERS)
def test_a_first_answer_in_pieces_says_it_once(text, expected, size):
    first = intro.FirstAnswer()
    taken = sent = ""
    for start in range(0, len(text), size):
        taken += text[start : start + size]
        sent += first.feed(text[start : start + size])
        assert sent or len(taken) < intro.HOLD_LIMIT
    sent += first.finish()
    assert sent == expected
    assert intro.OPEN_MARK not in sent and intro.CLOSE_MARK not in sent


@pytest.mark.parametrize(
    ("text", "own", "words"),
    [
        ("Your order ships tomorrow.", "Ihr KI-Helfer", EN),
        ("Ihre Bestellung kommt heute.", "your chatbot", "I" + DE[1:]),
        ("Your order ships tomorrow.", "ein virtueller Assistent", EN),
        ("Ihre Bestellung kommt heute.", "a virtual assistant", "I" + DE[1:]),
    ],
)
def test_a_first_answer_keeps_its_language_with_own_words_in_the_other_one(text, own, words):
    first = intro.FirstAnswer(own)
    assert first.feed(text) + first.finish() == f"{words} \u2013 {text}"


@pytest.mark.parametrize(
    ("text", "own", "expected", "greeting", "answer"),
    [
        # Too short to tell its language: the language of the call decides.
        ("Einen Moment, bitte.", None, "German", f"Einen Moment, bitte, {DE}.", "I" + DE[1:]),
        ("Einen Moment, bitte.", "your chatbot", "German", None, "I" + DE[1:]),
        ("Einen Moment, bitte.", "Ihr KI-Helfer", "German", None, "Ich bin Ihr KI-Helfer"),
        # Clear words decide by themselves, whatever the call expected.
        ("Your order ships tomorrow.", None, "German", None, EN),
        ("Ihre Bestellung kommt heute.", None, "English", None, "I" + DE[1:]),
        # Nothing chosen, and languages without prepared words, stay as they were.
        ("Einen Moment, bitte.", None, "English", None, EN),
        ("Einen Moment, bitte.", "Ihr KI-Helfer", "English", None, "Ihr KI-Helfer"),
        ("Un instant.", None, "French", None, EN),
    ],
)
def test_the_language_of_the_call_decides_for_an_unclear_text(
    text, own, expected, greeting, answer
):
    first = intro.FirstAnswer(own, expected=expected)
    assert first.feed(text) + first.finish() == f"{answer} \u2013 {text}"
    said = intro.complete_greeting(text, own, expected=expected)
    if greeting is not None:
        assert said == greeting
    assert said.count(answer[1:]) == 1
    # Said once: a completed greeting stays as it is.
    assert intro.complete_greeting(said, own, expected=expected) == said


def test_the_requests_name_the_words_in_use():
    for request in (intro.greeting_request, intro.answer_request, intro.voice_rule):
        assert "your digital assistant" in request() and "Ihr digitaler Assistent" in request()
        assert 'with these words: "your chatbot"' in request("your chatbot")
        assert request("your friendly helper") == request()


@pytest.mark.parametrize("own", [None, "your chatbot"])
def test_the_voice_doesnt_pass_on_what_it_has_just_said_about_being_an_ai(own):
    assert (
        "and go on with their request. If you have just said so yourself, leave it out when you "
        "pass on text from the application. Never claim to be a person"
    ) in intro.voice_rule(own)


@pytest.mark.parametrize("words", ["", " ", "a" * 121, "an AI\nbot", "an \u27e6AI\u27e7", "AI\x07"])
def test_words_are_one_short_line_without_marks(words):
    assert not intro.valid_words(words)


def test_a_models_own_items_lose_their_marks_at_every_depth():
    item = {"type": "message", "content": [{"text": "I'm \u27e6an AI\u27e7.", "index": 1}]}
    assert intro.unmarked([item]) == [
        {"type": "message", "content": [{"text": "I'm an AI.", "index": 1}]}
    ]


@pytest.mark.parametrize(
    "answer,left",
    [
        ("\u27e6I'm your digital assistant\u27e7 \u2013 the bill is paid.", "The bill is paid."),
        ("The bill, \u27e6I'm an AI\u27e7, is paid.", "The bill, I'm an AI, is paid."),
        ("\u27e6I'm your digital assistant\u27e7.", "I'm your digital assistant."),
        ("The bill is paid.", "The bill is paid."),
    ],
)
def test_an_answer_leaves_out_what_the_voice_said_meanwhile(answer, left):
    assert intro.without_introduction(answer) == left
    for size in (1, 3, 500):
        first = intro.FirstAnswer(said=lambda: True)
        pieces = [answer[start : start + size] for start in range(0, len(answer), size)]
        assert "".join(map(first.feed, pieces)) + first.finish() == left
        assert first.said_by == 0


@pytest.mark.parametrize("size", [1, 3, 500])
@pytest.mark.parametrize(
    ("text", "begins"),
    [
        ("Your order ships tomorrow. Anything else?", f"{EN} \u2013 Your order ships tomorrow. "),
        ("\u27e6I'm an AI\u27e7, and it is paid. Anything else?", "I'm an AI"),
        (
            "Good morning to you all! \u27e6I'm an AI\u27e7. It's paid.",
            "Good morning to you all! I'm an AI",
        ),
    ],
)
def test_a_first_answer_knows_where_it_has_said_it(text, begins, size):
    first = intro.FirstAnswer()
    sent = "".join(first.feed(text[start : start + size]) for start in range(0, len(text), size))
    assert sent[: first.said_by] == begins
