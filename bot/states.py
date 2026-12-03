from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    sex = State()
    province = State()
    name = State()


class CreateQuiz(StatesGroup):
    title = State()
    message = State()  # optional message shown on the quiz card
    contact = State()  # show the Telegram ID to passers, or publish anonymously
    prize = State()  # prize items (any mix of text, links, files); required when anonymous
    budget = State()  # pass limit: after how many passes it pauses
    visibility = State()  # public (random feed) or private (link only)
    question = State()
    answer = State()
    choices = State()  # multiple choice: waiting for the options
    correct = State()  # multiple choice: waiting for the correct option to be tapped


class EditQuiz(StatesGroup):
    """Text inputs of the quiz editor; data: quiz_id, question_id, option, prompt_id."""

    title = State()
    qtext = State()
    answer = State()
    otext = State()
    oadd = State()
    banner = State()  # waiting for a photo
    prize = State()  # waiting for a link/text or any file
    capacity = State()  # waiting for a number
    message = State()  # the quiz card's message


class Play(StatesGroup):
    answering = State()
    review = State()  # judge failed, answers kept for retry


class ProfileEdit(StatesGroup):
    name = State()
