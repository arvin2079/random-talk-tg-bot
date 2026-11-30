from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    sex = State()
    pref = State()
    bio = State()
    consent = State()


class CreateQuiz(StatesGroup):
    question = State()
    answer = State()
    min_correct = State()
    preview = State()


class EditQuiz(StatesGroup):
    answer = State()


class Play(StatesGroup):
    answering = State()
    review = State()  # judge failed, answers kept for retry


class ProfileEdit(StatesGroup):
    bio = State()


class AdminStates(StatesGroup):
    add_chat = State()
    setting_value = State()
    broadcast = State()
    broadcast_confirm = State()
    find_user = State()
