import streamlit as st
from datetime import date, datetime
from datetime import timedelta
import pandas as pd
import os
import requests
from dotenv import load_dotenv
from openai import OpenAI

env_path = os.path.join(os.path.dirname(__file__),".env")

# new
if not os.path.exists(env_path):
    with open(env_path, "w") as env_file:
        env_file.write("OPENROUTER_API_KEY=\n")

load_dotenv(env_path, override=True)


st.markdown(
    """
    <style>
    .stApp {
        background-color: #F5FBFF;
        font-family: 'Trebuchet MS', sans-serif;
    }

    h1, h2, h3, p,
    [data-testid="stMarkdownContainer"],
    [data-testid="stText"] {
        color: #011F3C !important;
        font-family: 'Trebuchet MS', sans-serif !important;
    }

    div[data-baseweb="tab-list"] {
        gap: 10px;
        background-color: #DCEEFF;
        padding: 10px;
        border-radius: 16px;
    }

    button[data-baseweb="tab"] {
        background-color: #EAF6FF;
        border: 1px solid #BFE3FF;
        border-radius: 12px;
        padding: 10px 16px;
    }

    button[data-baseweb="tab"] p {
        color: #011F3C !important;
        font-size: 15px;
        font-weight: 600;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: #011F3C;
    }

    button[data-baseweb="tab"][aria-selected="true"] p {
        color: white !important;
    }

    button[data-baseweb="tab"]:hover {
        background-color: #7FC8FF;
    }

    button[data-baseweb="tab"]:hover p {
        color: white !important;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #EAF6FF;
        color: #011F3C !important;
        border: 2px solid #BFE3FF;
        border-radius: 12px;
        font-weight: 600;
        font-family: 'Trebuchet MS', sans-serif;
    }

    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #7FC8FF;
        color: white !important;
        border-color: #7FC8FF;
    }
    </style>
    """,
    unsafe_allow_html=True
)


csv_path = 'habit.csv'
csv_path2 = 'completions.csv'
points_path = 'points.csv'
penguin_path = 'penguin.csv'







# new
def get_motivational_advice():
    try:
        response = requests.get("https://api.adviceslip.com/advice", timeout=10)

        if response.status_code == 200:
            advice_data = response.json()
            return advice_data["slip"]["advice"]

        return None

    except requests.exceptions.RequestException:
        return None
    







# new
def calculate_current_streak(completions_df, habit_name, frequency, goal):
    habit_logs = completions_df[completions_df["Habit"] == habit_name]

    if len(habit_logs) == 0:
        return 0

    habit_logs["Completion Date"] = pd.to_datetime(habit_logs["Completion Date"])

    if frequency == "Daily":
        habit_logs["Period"] = habit_logs["Completion Date"].dt.date
        current_period = date.today()
        previous_period = lambda value: value - timedelta(days=1)

    elif frequency == "Weekly":
        # The week starts on Saturday and ends on Friday!
        habit_logs["Period"] = (habit_logs["Completion Date"].dt.to_period("W-FRI"))
        current_period = pd.Timestamp.today().to_period("W-FRI")
        previous_period = lambda value: value - 1

    else:
        habit_logs["Period"] = (habit_logs["Completion Date"].dt.to_period("M"))
        current_period = pd.Timestamp.today().to_period("M")
        previous_period = lambda value: value - 1

    completion_counts = habit_logs.groupby("Period").size()

    completed_periods = set(completion_counts[completion_counts >= goal].index)

    if current_period not in completed_periods:
        current_period = previous_period(current_period)

    streak = 0

    while current_period in completed_periods:
        streak += 1
        current_period = previous_period(current_period)

    return streak







# new
def prepare_habit_summary(habits_df, completions_df):
    summary_rows = []

    for i, row in habits_df.iterrows():
        habit_name = row["Habit"]
        frequency = row["Frequency"]
        goal = int(row["Goal"])

        habit_completions = completions_df[completions_df["Habit"] == habit_name]

        total_completions = len(habit_completions)

        current_streak = calculate_current_streak(completions_df,
                                                    habit_name,
                                                    frequency,
                                                    goal)

        summary_rows.append({"Habit": habit_name,
                            "Frequency": frequency,
                            "Goal": goal,
                            "Total Completions": total_completions,
                            "Current Streak": current_streak})

    return pd.DataFrame(summary_rows)








# new
def get_habit_coach_advice(habit_summary):
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        return None

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    habit_data = habit_summary.to_string(index=False)

    prompt = f"""   Here is the user's habit tracking summary:

                    {habit_data}

                    Act as a supportive personal habit coach.

                    Please:
                    1. Give short personalized advice.
                    2. Identify possible burnout or overload patterns.
                    3. Suggest one habit stacking routine.
                    4. Use simple and encouraging language.
                    5. Do not invent information that is not in the data.
                 """

    try:
        completion = client.chat.completions.create(
            model="openrouter/free",
            messages=[{"role": "system", 
                       "content": ("You are a supportive personal habit coach. "
                                   "Give practical, simple, and kind advice.")},
                      {"role": "user",
                       "content": prompt}], temperature=0.3)

        return completion.choices[0].message.content

    except Exception as error:
        st.error(f"OpenRouter error: {error}")
        return None









# Auto reset
if os.path.exists(csv_path):
    reset_df = pd.read_csv(csv_path)

    if 'Progress' not in reset_df.columns:
        reset_df['Progress'] = 0

    if 'Last Reset' not in reset_df.columns:
        reset_df['Last Reset'] = str(date.today())

    today = date.today()

    for i, row in reset_df.iterrows():
        frequency = row['Frequency']
        last_reset_parts = str(row['Last Reset']).split('-')
        reset_year = int(last_reset_parts[0])
        reset_month = int(last_reset_parts[1])
        reset_day = int(last_reset_parts[2])
        last_reset = date(reset_year, reset_month, reset_day)

        days_after_saturday = (today.weekday() - 5) % 7
        saturday = today - timedelta(days=days_after_saturday)

        if frequency == 'Weekly' and last_reset < saturday:
            reset_df.loc[i, 'Progress'] = 0
            reset_df.loc[i, 'Last Reset'] = str(today)

        if frequency == 'Daily' and last_reset < today:
            reset_df.loc[i, 'Progress'] = 0
            reset_df.loc[i, 'Last Reset'] = str(today)

        elif frequency == 'Weekly' and (today - last_reset).days >= 7:
            reset_df.loc[i, 'Progress'] = 0
            reset_df.loc[i, 'Last Reset'] = str(today)

        elif frequency == 'Monthly' and (last_reset.month != today.month or last_reset.year != today.year):
            reset_df.loc[i, 'Progress'] = 0
            reset_df.loc[i, 'Last Reset'] = str(today)

    reset_df.to_csv(csv_path, index=False)


st.title('🐧 Penguins Habit Tracker')
st.header('Build positive habits and track your progress!')
st.subheader('Choose a page:')

# new: the tab 7
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(['Dashboard', 'Add habit', 'Log Completion', 'Statistics', 'Edit Habit', 'View all habits', 'AI Habit Coach'])


with tab1:
    st.header('Dashboard🏠')

    total_points = 0
    fish_fed = 0

    if os.path.exists(points_path):
        points_df = pd.read_csv(points_path)

        for i, row in points_df.iterrows():
            total_points = total_points + row['Points']

    if os.path.exists(penguin_path):
        penguin_df = pd.read_csv(penguin_path)

        if len(penguin_df) > 0:
            feed_date = penguin_df['Feed Date'].iloc[0]
            fish_fed = penguin_df['Fish Fed'].iloc[0]

            if feed_date != str(date.today()):
                fish_fed = 0
                penguin_df.loc[0, 'Feed Date'] = str(date.today())
                penguin_df.loc[0, 'Fish Fed'] = 0
                penguin_df.to_csv(penguin_path, index=False)
        else:
            penguin_data = {'Feed Date': str(date.today()), 'Fish Fed': 0}
            penguin_df = pd.DataFrame([penguin_data])
            penguin_df.to_csv(penguin_path, index=False)

    else:
        penguin_data = {'Feed Date': str(date.today()), 'Fish Fed': 0}
        penguin_df = pd.DataFrame([penguin_data])
        penguin_df.to_csv(penguin_path, index=False)



    st.subheader('🐧 Your Penguin')
    feed_penguin = st.button('Feed Penguin 🐟')

    if feed_penguin:
        if fish_fed >= 6:
            st.success('Your penguin is already full today! 🐧✨')

        elif total_points < 10:
            st.warning('You need 10 points to feed your penguin.')

        else:
            points_data = {'Action': 'Feed Penguin', 'Points': -10, 'Date': date.today()}
            spend_points = pd.DataFrame([points_data])

            if os.path.exists(points_path):
                old_points = pd.read_csv(points_path)
                updated_points = pd.concat([old_points, spend_points], ignore_index=True)
            else:
                updated_points = spend_points

            updated_points.to_csv(points_path, index=False)
            total_points = total_points - 10
            fish_fed = fish_fed + 1
            penguin_df.loc[0, 'Feed Date'] = str(date.today())
            penguin_df.loc[0, 'Fish Fed'] = fish_fed
            penguin_df.to_csv(penguin_path, index=False)
            st.success(f'Your penguin ate one fish! 🐟 {fish_fed} / 6')

            if fish_fed == 6:
                st.success('Your penguin is full and happy! 🐧💙')

    st.write(f'⭐ Total Points: {total_points}')
    st.write(f'🐟 Fish eaten today: {fish_fed} / 6')
    st.write('One fish costs 10 points.')


with tab2:
    st.header('Add habit➕')

    with st.form('adding'):
        habit_name = st.text_input('Habit name')
        frequency = st.selectbox('Select the frequency of your habit', ('Daily', 'Weekly', 'Monthly'))
        goal = st.number_input('How many times do you want it done?', min_value=1)
        category = st.selectbox('What is the category of your habit?', ('Productivity', 'Health', 'Hygiene', 'Nutrition', 'Movement', 'Gratitude', 'Other'))
        start_date = st.date_input('Choose the date you want to start:', date.today(), min_value=date.today())
        add_habit = st.form_submit_button('Add habit➕')

    if add_habit:
        if habit_name.strip() == '':
            st.warning('You have to write a name for your habit.')

        else:
            habit_exists = False

            if os.path.exists(csv_path):
                existing_df = pd.read_csv(csv_path)
                same_habit = existing_df[existing_df['Habit'] == habit_name]

                if len(same_habit) > 0:
                    habit_exists = True

            if habit_exists:
                st.warning('This habit already exists.')

            else:
                data_form = {'Habit': habit_name, 'Frequency': frequency, 'Goal': goal, 'Category': category, 'Start date': start_date, 'Progress': 0, 'Last Reset': date.today()}
                new_habit = pd.DataFrame([data_form])

                if os.path.exists(csv_path):
                    existing_df = pd.read_csv(csv_path)
                    updated_df = pd.concat([existing_df, new_habit], ignore_index=True)
                    updated_df.to_csv(csv_path, index=False)
                else:
                    new_habit.to_csv(csv_path, index=False)

                st.success('New habit is added!')


with tab3:
    st.header('Log Completion🟢')

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)

        if len(df) == 0:
            st.warning('YOU HAVE TO ADD HABITS')

        else:
            active_habits = []

            for i, row in df.iterrows():
                habit = row['Habit']
                progress = row['Progress']
                goal = row['Goal']

                start_parts = str(row['Start date']).split('-')
                start_year = int(start_parts[0])
                start_month = int(start_parts[1])
                start_day = int(start_parts[2])
                habit_start = date(start_year, start_month, start_day)

                if habit_start > date.today():
                    progress = goal

                if progress < goal:
                    active_habits.append(habit)

            if len(active_habits) > 0:
                selected_habit = st.selectbox('Select the habit you want to complete:', active_habits)
                complete_habit = st.button('Complete habit')

                if complete_habit:
                    habit_row = df[df['Habit'] == selected_habit]
                    progress = habit_row['Progress'].iloc[0]
                    goal = habit_row['Goal'].iloc[0]
                    new_progress = progress + 1
                    df.loc[df['Habit'] == selected_habit, 'Progress'] = new_progress
                    df.to_csv(csv_path, index=False)
                    completion_data = {'Habit': selected_habit, 'Completion Date': date.today(),'Completion Time': datetime.now().time()}
                    completion_df = pd.DataFrame([completion_data])

                    if os.path.exists(csv_path2):
                        existing_completions = pd.read_csv(csv_path2)
                        updated_completions = pd.concat([existing_completions, completion_df],ignore_index=True)
                    else:
                        updated_completions = completion_df

                    updated_completions.to_csv(csv_path2, index=False)

                    motivational_advice = get_motivational_advice()

                    if motivational_advice:
                        st.info(f"🌟 Motivational advice: {motivational_advice}")
                    else:
                        st.info("🌟 Keep going! Every small step counts.")

                    st.write(f'Progress: {new_progress} / {goal}')

                    if new_progress < goal:
                        st.write(f'You have {goal - new_progress} left')

                    else:
                        st.success(f'You completed {selected_habit} habit 🎉!')
                        points_data = {'Action': selected_habit,'Points': 10,'Date': date.today()}
                        new_points = pd.DataFrame([points_data])

                        if os.path.exists(points_path):
                            old_points = pd.read_csv(points_path)
                            updated_points = pd.concat(
                                [old_points, new_points],
                                ignore_index=True
                            )
                        else:
                            updated_points = new_points

                        updated_points.to_csv(points_path, index=False)
                        st.success('You earned 10 points! ⭐')

            else:
                st.success('You completed all your current habit goals! 🎉')

    else:
        st.warning('YOU HAVE TO ADD HABITS')


with tab4:
    st.header('Statistics📊')

    if os.path.exists(csv_path):
        habits_df = pd.read_csv(csv_path)

        if len(habits_df) == 0:
            st.warning('YOU HAVE TO ADD HABITS')

        else:
            for i, row in habits_df.iterrows():
                habit = row['Habit']
                goal = row['Goal']
                progress = row['Progress']
                completion_rate = (progress / goal) * 100

                if completion_rate > 100:
                    completion_rate = 100

                st.subheader(habit)
                st.write(f'Progress: {progress} / {goal}')
                st.write(f'Completion rate: {completion_rate:.0f}%')

                if progress >= goal:
                    st.success('Goal completed! 🎉')
                else:
                    st.write(f'Remaining: {goal - progress}')

                st.write('---')

    else:
        st.warning('YOU HAVE TO ADD HABITS')


with tab5:
    st.header('Edit Habit✍🏻')

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)

        if len(df) == 0:
            st.warning('YOU HAVE TO ADD HABITS FIRST!')

        else:
            selected_habit = st.selectbox('Select the habit you want to edit:', df['Habit'])
            habit_row = df[df['Habit'] == selected_habit]
            current_frequency = habit_row['Frequency'].iloc[0]
            frequency_options = ['Daily', 'Weekly', 'Monthly']
            frequency_index = 0

            for i in range(len(frequency_options)):
                if frequency_options[i] == current_frequency:
                    frequency_index = i

            current_category = str(habit_row['Category'].iloc[0]).title()
            category_options = ['Productivity','Health','Hygiene','Nutrition','Movement','Gratitude','Other']
            category_index = 0

            for i in range(len(category_options)):
                if category_options[i] == current_category:
                    category_index = i

            new_name = st.text_input('Habit name',value=habit_row['Habit'].iloc[0])
            new_frequency = st.selectbox('Frequency', frequency_options, index=frequency_index)
            new_goal = st.number_input('Goal', min_value=1, value=int(habit_row['Goal'].iloc[0]))
            new_category = st.selectbox('Category', category_options, index=category_index)
            save_changes = st.button('Save Changes')
            delete_habit = st.button('Delete habit')

            if save_changes:
                if new_name.strip() == '':
                    st.warning('The habit name cannot be empty.')
                elif new_name != selected_habit and len(df[df['Habit'] == new_name]) > 0:
                    st.warning('This habit already exists.')
                else:
                    df.loc[df['Habit'] == selected_habit, 'Habit'] = new_name
                    df.loc[df['Habit'] == selected_habit,'Frequency'] = new_frequency
                    df.loc[df['Habit'] == selected_habit,'Goal'] = new_goal
                    df.loc[df['Habit'] == selected_habit,'Category'] = new_category
                    df.to_csv(csv_path, index=False)

                    if os.path.exists(csv_path2):
                        completions_df = pd.read_csv(csv_path2)
                        completions_df.loc[completions_df['Habit'] == selected_habit, 'Habit'] = new_name
                        completions_df.to_csv(csv_path2, index=False)

                    st.success('Habit updated successfully!')

            if delete_habit:
                df = df[df['Habit'] != selected_habit]
                df.to_csv(csv_path, index=False)

                if os.path.exists(csv_path2):
                    completions_df = pd.read_csv(csv_path2)
                    completions_df = completions_df[completions_df['Habit'] != selected_habit]
                    completions_df.to_csv(csv_path2, index=False)

                st.success('Habit deleted successfully!')

    else:
        st.warning('YOU HAVE TO ADD HABITS')


with tab6:
    st.header('View all habits👀')

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)

        if len(df) == 0:
            st.warning('YOU HAVE TO ADD HABITS')
        else:
            st.dataframe(df)

    else:
        st.warning('YOU HAVE TO ADD HABITS')






# new
with tab7:
    st.header("🤖 Personal Habit Coach")

    st.write("The coach analyzes your completions and streaks "
             "to give personalized advice.")

    generate_advice = st.button("Generate My Habit Advice")

    if generate_advice:
        if not os.getenv("OPENROUTER_API_KEY"):
            st.warning("OPENROUTER_API_KEY was not found in the .env file.")

        elif not os.path.exists(csv_path):
            st.warning("You have to add habits first.")

        elif not os.path.exists(csv_path2):
            st.warning("You have to log some completions first.")

        else:
            habits_df = pd.read_csv(csv_path)
            completions_df = pd.read_csv(csv_path2)

            if len(habits_df) == 0 or len(completions_df) == 0:
                st.warning("There is not enough habit data yet.")

            else:
                habit_summary = prepare_habit_summary(habits_df, completions_df)

                st.subheader("Your Habit Summary")
                st.dataframe(habit_summary)

                with st.spinner("Your habit coach is thinking..."):
                    coach_advice = get_habit_coach_advice(habit_summary)

                if coach_advice:
                    st.success("Your personalized advice is ready!")
                    st.write(coach_advice)
                else:
                    st.error("The AI service is unavailable. Please try again.")
