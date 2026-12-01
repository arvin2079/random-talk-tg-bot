from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    sex = State()
    province = State()
    name = State()
    bio = State()


class CreateQuiz(StatesGroup):
    question = State()
    answer = State()
    choices = State()  # multiple choice: waiting for the options
    correct = State()  # multiple choice: waiting for the correct option to be tapped
    min_correct = State()
    preview = State()


class EditQuiz(StatesGroup):
    answer = State()


class Play(StatesGroup):
    answering = State()
    review = State()  # judge failed, answers kept for retry


class ProfileEdit(StatesGroup):
    bio = State()
    name = State()
