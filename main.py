import discord
from discord import app_commands
import mysql.connector
from datetime import datetime, timedelta
import random
import asyncio
import os
import string
import json
from collections import defaultdict
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
bot = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)

base_dir = os.path.dirname(os.path.abspath(__file__))

CHANNEL_ID = int(os.getenv('CHANNEL_ID', '1288124712948'))
XP_CONFIG = {
    'base': 10,
    'scrambled': 15,
    'sentence': 20,
    'hard_drop': 25,
    'boss_round': 50,
    'trivia': 15,
    'math': 12,
    'reaction': 8,
}

STREAK_BONUSES = {
    2: 1.1,
    5: 1.3,
    10: 1.5,
}

def ensure_database():
    try:
        conn = mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASSWORD', ''),
            port=int(os.getenv('DB_PORT', 3306))
        )
        cur = conn.cursor()
        
        cur.execute("CREATE DATABASE IF NOT EXISTS typing_bot")
        cur.execute("USE typing_bot")
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT PRIMARY KEY AUTO_INCREMENT,
                discord_id BIGINT UNIQUE NOT NULL,
                username VARCHAR(255) NOT NULL,
                xp INT DEFAULT 0,
                level INT DEFAULT 1,
                streak INT DEFAULT 0,
                total_wins INT DEFAULT 0,
                total_losses INT DEFAULT 0,
                perks TEXT,
                secret_commands_unlocked BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS words (
                id INT PRIMARY KEY AUTO_INCREMENT,
                word VARCHAR(50) NOT NULL,
                difficulty INT DEFAULT 1,
                used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS streaks (
                id INT PRIMARY KEY AUTO_INCREMENT,
                discord_id BIGINT UNIQUE NOT NULL,
                current_streak INT DEFAULT 0,
                best_streak INT DEFAULT 0,
                multiplier DECIMAL(3,2) DEFAULT 1.00,
                FOREIGN KEY (discord_id) REFERENCES users(discord_id)
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS challenges (
                id INT PRIMARY KEY AUTO_INCREMENT,
                user1_id BIGINT NOT NULL,
                user2_id BIGINT,
                challenge_type VARCHAR(50),
                wager INT DEFAULT 0,
                winner_id BIGINT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY (user1_id) REFERENCES users(discord_id),
                FOREIGN KEY (user2_id) REFERENCES users(discord_id)
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INT PRIMARY KEY AUTO_INCREMENT,
                event_type VARCHAR(50),
                active BOOLEAN DEFAULT TRUE,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP,
                top_winners TEXT
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS activity_log (
                id INT PRIMARY KEY AUTO_INCREMENT,
                discord_id BIGINT NOT NULL,
                channel_id BIGINT NOT NULL,
                message_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (discord_id) REFERENCES users(discord_id)
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS perks (
                id INT PRIMARY KEY AUTO_INCREMENT,
                discord_id BIGINT NOT NULL,
                perk_name VARCHAR(50),
                active BOOLEAN DEFAULT TRUE,
                expires_at TIMESTAMP,
                FOREIGN KEY (discord_id) REFERENCES users(discord_id)
            )
        """)
        
        conn.commit()
        cur.close()
        conn.close()
        
        conn = mysql.connector.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASSWORD', ''),
            database='typing_bot',
            port=int(os.getenv('DB_PORT', 3306))
        )
        cur = conn.cursor()
        
        try:
            cur.execute("ALTER TABLE users ADD COLUMN streak INT DEFAULT 0")
        except mysql.connector.Error:
            pass
        
        try:
            cur.execute("ALTER TABLE users ADD COLUMN last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        except mysql.connector.Error:
            pass
        
        try:
            cur.execute("ALTER TABLE users ADD COLUMN total_wins INT DEFAULT 0")
        except mysql.connector.Error:
            pass
        
        try:
            cur.execute("ALTER TABLE users ADD COLUMN total_losses INT DEFAULT 0")
        except mysql.connector.Error:
            pass
        
        conn.commit()
        cur.close()
        conn.close()
        
        print("✅ Database initialized successfully!")
    except mysql.connector.Error as err:
        print(f"Database setup error: {err}")

current_challenge = None
claimed = False
challenge_type = None
challenge_difficulty = 1
activity_tracker = defaultdict(list)
challenge_message_id = None

words_file = os.path.join(base_dir, 'words.txt')
if not os.path.exists(words_file):
    raise FileNotFoundError(f"Words file not found: {words_file}")
with open(words_file, 'r', encoding='utf-8') as f:
    words = [line.strip() for line in f if line.strip()]

sentences_file = os.path.join(base_dir, 'sentences.txt')
if not os.path.exists(sentences_file):
    raise FileNotFoundError(f"Sentences file not found: {sentences_file}")
with open(sentences_file, 'r', encoding='utf-8') as f:
    sentences = [line.strip() for line in f if line.strip()]

trivia_file = os.path.join(base_dir, 'trivia.txt')
if not os.path.exists(trivia_file):
    raise FileNotFoundError(f"Trivia file not found: {trivia_file}")
trivia_questions = []
with open(trivia_file, 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if '|' in line:
            q, a = line.split('|', 1)
            answers = a.split(',')
            trivia_questions.append((q, answers))

math_file = os.path.join(base_dir, 'math_problems.txt')
if not os.path.exists(math_file):
    raise FileNotFoundError(f"Math problems file not found: {math_file}")
math_problems = []
with open(math_file, 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if '|' in line:
            expr, ans = line.split('|', 1)
            math_problems.append((expr, ans))

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database='typing_bot',
        port=int(os.getenv('DB_PORT', 3306))
    )

def get_user(discord_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE discord_id = %s", (discord_id,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return result

def create_user(discord_id, username):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO users (discord_id, username, xp, level, streak, total_wins, total_losses, perks, secret_commands_unlocked)
        VALUES (%s, %s, 0, 1, 0, 0, 0, NULL, FALSE)
    """, (discord_id, username))
    cur.execute("""
        INSERT INTO streaks (discord_id, current_streak, best_streak, multiplier)
        VALUES (%s, 0, 0, 1.00)
    """, (discord_id,))
    conn.commit()
    cur.close()
    conn.close()

def update_xp(discord_id, xp_gain, bonus_type='base'):
    user = get_user(discord_id)
    if not user:
        create_user(discord_id, str(discord_id))
        user = get_user(discord_id)
    
    multiplier = get_streak_multiplier(discord_id)
    actual_xp = int(xp_gain * multiplier)
    new_xp = user[3] + actual_xp
    new_level = (new_xp // 100) + 1
    old_level = user[4]
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE users SET xp = %s, level = %s, last_activity = NOW()
        WHERE discord_id = %s
    """, (new_xp, new_level, discord_id))
    conn.commit()
    cur.close()
    conn.close()
    
    return new_level, old_level != new_level, actual_xp

def get_streak_multiplier(discord_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT multiplier FROM streaks WHERE discord_id = %s", (discord_id,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return float(result[0]) if result else 1.0

def update_streak(discord_id, won=True):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT current_streak, best_streak FROM streaks WHERE discord_id = %s", (discord_id,))
    result = cur.fetchone()
    
    if won:
        if result:
            new_streak = result[0] + 1
            best_streak = max(new_streak, result[1])
            multiplier = 1.0
            for threshold, mult in sorted(STREAK_BONUSES.items()):
                if new_streak >= threshold:
                    multiplier = mult
            
            cur.execute("""
                UPDATE streaks SET current_streak = %s, best_streak = %s, multiplier = %s
                WHERE discord_id = %s
            """, (new_streak, best_streak, multiplier, discord_id))
        else:
            new_streak = 1
            best_streak = 1
            multiplier = 1.0
            cur.execute("INSERT INTO streaks (discord_id, current_streak, best_streak, multiplier) VALUES (%s, %s, %s, %s)", (discord_id, new_streak, best_streak, multiplier))
        
        cur.execute("UPDATE users SET streak = %s, total_wins = total_wins + 1 WHERE discord_id = %s", (new_streak, discord_id))
    else:
        if result:
            cur.execute("UPDATE streaks SET current_streak = 0, multiplier = 1.00 WHERE discord_id = %s", (discord_id,))
        else:
            cur.execute("INSERT INTO streaks (discord_id, current_streak, best_streak, multiplier) VALUES (%s, 0, 0, 1.0)", (discord_id,))
        
        cur.execute("UPDATE users SET streak = 0, total_losses = total_losses + 1 WHERE discord_id = %s", (discord_id,))
    
    conn.commit()
    cur.close()
    conn.close()

def log_activity(discord_id, channel_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO activity_log (discord_id, channel_id, message_timestamp)
        VALUES (%s, %s, NOW())
    """, (discord_id, channel_id))
    conn.commit()
    cur.close()
    conn.close()

def scramble_word(word):
    letters = list(word)
    random.shuffle(letters)
    return ''.join(letters)

def get_random_trivia():
    return random.choice(trivia_questions)

def get_random_math():
    return random.choice(math_problems)

def generate_challenge():
    global challenge_type, challenge_difficulty
    challenge_type = random.choices(
        ['word', 'scrambled', 'sentence', 'trivia', 'math', 'reaction', 'hard_drop'],
        weights=[15, 15, 10, 15, 20, 10, 15],
        k=1
    )[0]

    if challenge_type == 'word':
        challenge_difficulty = 2
        return generate_word(min_length=5), challenge_type
    elif challenge_type == 'scrambled':
        challenge_difficulty = 4
        original = generate_word(hard=False, min_length=6)
        scrambled_word = scramble_word(original)
        return (scrambled_word, original), 'scrambled'
    elif challenge_type == 'sentence':
        challenge_difficulty = 6
        return random.choice(sentences), 'sentence'
    elif challenge_type == 'trivia':
        challenge_difficulty = 4
        question, answers = get_random_trivia()
        return (question, answers), 'trivia'
    elif challenge_type == 'math':
        challenge_difficulty = 4
        problem, answer = get_random_math()
        return (problem, answer), 'math'
    elif challenge_type == 'hard_drop':
        challenge_difficulty = 8
        hard_word = generate_word(hard=True)
        return hard_word, 'hard_drop'
    else:
        challenge_difficulty = 2
        return "⚡ FIRST TO REACT WITH ✅ WINS! ⚡", 'reaction'

def generate_word(hard=False, min_length=0):
    if hard:
        candidates = [w for w in words if len(w) > 8]
    else:
        candidates = [w for w in words if len(w) >= min_length]
    return random.choice(candidates) if candidates else random.choice(words)

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')
    await tree.sync()
    
    ensure_database()
    
    bot.loop.create_task(send_challenge_task())
    bot.loop.create_task(boss_round_scheduler())

def check_channel_activity(channel_id, time_window_mins=2):
    """Check if channel has 5-10 messages in last N minutes"""
    now = datetime.now()
    cutoff_time = now - timedelta(minutes=time_window_mins)
    
    recent_messages = [
        msg_time for msg_time in activity_tracker.get(channel_id, [])
        if msg_time > cutoff_time
    ]
    
    activity_tracker[channel_id] = recent_messages
    
    return 5 <= len(recent_messages) <= 10, len(recent_messages)

def is_chat_dead(channel_id, time_window_mins=5):
    """Check if no messages in last N minutes"""
    now = datetime.now()
    cutoff_time = now - timedelta(minutes=time_window_mins)
    
    recent_activity = [
        msg_time for msg_time in activity_tracker.get(channel_id, [])
        if msg_time > cutoff_time
    ]
    
    return len(recent_activity) == 0

async def send_challenge_task():
    await bot.wait_until_ready()
    channel = bot.get_channel(CHANNEL_ID)
    initial_wait = True
    
    while True:
        try:
            global current_challenge, claimed, challenge_type, challenge_difficulty
            
            if initial_wait:
                await asyncio.sleep(30)
                initial_wait = False
            
            if is_chat_dead(CHANNEL_ID, time_window_mins=3):
                await asyncio.sleep(random.randint(30, 60))
                continue
            
            is_active, msg_count = check_channel_activity(CHANNEL_ID)
            
            if is_active or msg_count > 0:
                challenge_data, challenge_type = generate_challenge()
                claimed = False
                
                embed = discord.Embed(title="⚡ TYPING CHALLENGE ⚡", color=0xFF6B6B)
                
                if isinstance(challenge_data, tuple):
                    if challenge_type == 'trivia':
                        question, _ = challenge_data
                        embed.description = f"**{question}**"
                    elif challenge_type == 'math':
                        problem, _ = challenge_data
                        embed.description = f"**Solve: {problem}**"
                    elif challenge_type == 'scrambled':
                        scrambled_word, _ = challenge_data
                        embed.description = f"Unscramble: **{scrambled_word}**\nHint: Unlock hint with `/hint`"
                else:
                    if challenge_type == 'sentence':
                        embed.description = f"Type: **{challenge_data}**"
                    elif challenge_type == 'hard_drop':
                        embed.description = f"💥 HARD DROP: Type this FAST! -> **{challenge_data}**"
                    elif challenge_type == 'reaction':
                        embed.description = challenge_data
                    else:
                        embed.description = f"Type: **{challenge_data}**"
                
                embed.set_footer(text=f"Difficulty: {challenge_difficulty} | Type to win!")
                current_challenge = challenge_data
                
                msg = await channel.send(embed=embed)
                
                if challenge_type == 'reaction':
                    await msg.add_reaction('✅')
                    global challenge_message_id
                    challenge_message_id = msg.id
                
                await asyncio.sleep(random.randint(120, 300))
            else:
                await asyncio.sleep(random.randint(30, 60))
        
        except Exception as e:
            print(f"Error in send_challenge_task: {e}")
            await asyncio.sleep(30)

async def boss_round_scheduler():
    """Schedule boss rounds every 30 minutes"""
    await bot.wait_until_ready()
    
    while True:
        try:
            await asyncio.sleep(1800)
            channel = bot.get_channel(CHANNEL_ID)
            
            hard_word = generate_word(hard=True)
            embed = discord.Embed(
                title="👑 BOSS ROUND 👑",
                description=f"Type: **{hard_word}**\n\n🏆 **MASSIVE REWARDS** 🏆\n50 XP per win!\n",
                color=0xFFD700
            )
            embed.add_field(name="Top 3 Winners", value="Will receive special rewards!", inline=False)
            
            await channel.send(embed=embed)
            
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO events (event_type, active, started_at)
                VALUES ('boss_round', TRUE, NOW())
            """)
            conn.commit()
            cur.close()
            conn.close()
        
        except Exception as e:
            print(f"Error in boss_round_scheduler: {e}")

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    
    user = get_user(message.author.id)
    if not user:
        create_user(message.author.id, str(message.author))
    
    log_activity(message.author.id, message.channel.id)
    activity_tracker[message.channel.id].append(datetime.now())
    
    global current_challenge, claimed, challenge_type
    
    if current_challenge is None or claimed or message.channel.id != CHANNEL_ID:
        return
    
    print(f"Received message: '{message.content}' in channel {message.channel.id}, expected channel {CHANNEL_ID}")
    print(f"Current challenge: {current_challenge}, type: {challenge_type}, claimed: {claimed}")
    
    correct = False
    xp_gain = 0
    
    if challenge_type == 'trivia':
        _, valid_answers = current_challenge
        correct = message.content.lower().strip() in [a.lower() for a in valid_answers]
        xp_gain = XP_CONFIG['trivia']
        print(f"Trivia check: '{message.content.lower().strip()}' in {valid_answers} = {correct}")
    elif challenge_type == 'math':
        _, answer = current_challenge
        correct = message.content.strip() == answer
        xp_gain = XP_CONFIG['math']
        print(f"Math check: '{message.content.strip()}' == '{answer}' = {correct}")
    elif challenge_type == 'scrambled':
        scrambled_word, solution = current_challenge
        correct = message.content.strip().lower() == solution.lower()
        xp_gain = XP_CONFIG['scrambled']
        print(f"Scrambled check: '{message.content.strip().lower()}' == '{solution.lower()}' = {correct}")
    elif challenge_type == 'sentence':
        correct = message.content == current_challenge
        xp_gain = XP_CONFIG['sentence']
        print(f"Sentence check: '{message.content}' == '{current_challenge}' = {correct}")
    elif challenge_type == 'hard_drop':
        correct = message.content.lower().strip() == current_challenge.lower()
        xp_gain = XP_CONFIG['hard_drop']
        print(f"Hard drop check: '{message.content.lower().strip()}' == '{current_challenge.lower()}' = {correct}")
    else:
        correct = message.content.lower() == current_challenge.lower()
        xp_gain = XP_CONFIG['base']
        print(f"Word check: '{message.content.lower()}' == '{current_challenge.lower()}' = {correct}")
    
    print(f"Correct: {correct}")
    
    if correct:
        claimed = True
        new_level, leveled_up, actual_xp = update_xp(message.author.id, xp_gain, bonus_type=challenge_type)
        update_streak(message.author.id, won=True)
        
        level_text = f" 📈 **LEVEL UP!** Level {new_level}!" if leveled_up else ""
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT current_streak FROM streaks WHERE discord_id = %s", (message.author.id,))
        streak_result = cur.fetchone()
        cur.close()
        conn.close()
        
        current_streak = streak_result[0] if streak_result else 0
        
        streak_bonus = ""
        if current_streak == 2:
            streak_bonus = " 🔥 **2-WIN STREAK BONUS!**"
        elif current_streak == 5:
            streak_bonus = " 🔥🔥 **5-WIN STREAK! 30% XP MULTIPLIER!**"
        elif current_streak == 10:
            streak_bonus = " 🔥🔥🔥 **10-WIN STREAK! 50% XP MULTIPLIER!**"
        
        response = f"🎯 {message.author.mention} wins! **+{actual_xp} XP**{streak_bonus}{level_text}\n**Streak:** {current_streak} 🔥"
        await message.channel.send(response)
        current_challenge = None
        challenge_message_id = None

@bot.event
async def on_reaction_add(reaction, user):
    if user == bot.user:
        return
    
    global current_challenge, claimed, challenge_type, CHANNEL_ID, challenge_message_id
    
    if claimed or challenge_type != 'reaction' or current_challenge is None:
        return
    if reaction.message.channel.id != CHANNEL_ID or reaction.message.id != challenge_message_id:
        return
    
    if str(reaction.emoji) == '✅':
        claimed = True
        user_obj = get_user(user.id)
        if not user_obj:
            create_user(user.id, str(user))
        
        new_level, leveled_up, actual_xp = update_xp(user.id, XP_CONFIG['reaction'])
        update_streak(user.id, won=True)
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT current_streak FROM streaks WHERE discord_id = %s", (user.id,))
        streak_result = cur.fetchone()
        cur.close()
        conn.close()
        
        current_streak = streak_result[0] if streak_result else 0
        
        response = f"⚡ {user.mention} reacted first! **+{actual_xp} XP** | Streak: {current_streak} 🔥"
        await reaction.message.channel.send(response)
        current_challenge = None
        challenge_message_id = None

@tree.command(name="leaderboard", description="Show the XP leaderboard")
async def leaderboard(interaction):
    """Show global leaderboard"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, xp, level FROM users ORDER BY xp DESC LIMIT 10
    """)
    results = cur.fetchall()
    cur.close()
    conn.close()
    
    embed = discord.Embed(title=f"🏆 Global Leaderboard", color=0xFFD700)
    
    medals = ['🥇', '🥈', '🥉']
    for i, (username, xp, level) in enumerate(results, 1):
        medal = medals[i-1] if i <= 3 else f"{i}."
        embed.add_field(
            name=f"{medal} {username}",
            value=f"**Level {level}** • {xp} XP",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@tree.command(name="daily_leaderboard", description="Show daily XP leaderboard")
async def daily_leaderboard(interaction):
    """Show leaderboard for current day"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT u.username, COUNT(*) as wins, SUM(
            CASE 
                WHEN u.streak > 0 THEN 10 * (1 + u.streak * 0.1)
                ELSE 10
            END
        ) as daily_xp
        FROM users u
        WHERE DATE(u.last_activity) = DATE(NOW())
        GROUP BY u.discord_id, u.username
        ORDER BY daily_xp DESC
        LIMIT 10
    """)
    results = cur.fetchall()
    cur.close()
    conn.close()
    
    embed = discord.Embed(title="📅 Daily Leaderboard", color=0x4ECDC4)
    medals = ['🥇', '🥈', '🥉']
    
    for i, (username, wins, daily_xp) in enumerate(results, 1):
        medal = medals[i-1] if i <= 3 else f"{i}."
        embed.add_field(
            name=f"{medal} {username}",
            value=f"**{wins}** wins • {int(daily_xp) if daily_xp else 0} XP today",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@tree.command(name="stats", description="Check your personal stats and rank")
async def stats(interaction):
    """Show personal stats"""
    user_id = interaction.user.id
    user = get_user(user_id)
    
    if not user:
        await interaction.response.send_message("❌ You haven't played yet! Type in a challenge to get started!")
        return
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT current_streak, best_streak FROM streaks WHERE discord_id = %s", (user_id,))
        streak_data = cur.fetchone()
        
        cur.execute("SELECT COUNT(*) FROM users WHERE xp > %s", (user[3],))
        rank = cur.fetchone()[0] + 1
        cur.close()
        conn.close()
        
        embed = discord.Embed(title=f"📊 {interaction.user.name}'s Stats", color=0x95E1D3)
        embed.add_field(name="Level", value=f"**{user[4]}**", inline=True)
        embed.add_field(name="Total XP", value=f"**{user[3]}**", inline=True)
        embed.add_field(name="Global Rank", value=f"**#{rank}**", inline=True)
        
        if streak_data:
            embed.add_field(name="Current Streak", value=f"**{streak_data[0]}** 🔥", inline=True)
            embed.add_field(name="Best Streak", value=f"**{streak_data[1]}** 🏆", inline=True)
        
        embed.add_field(name="Wins", value=f"**{user[6]}**", inline=True)
        embed.add_field(name="Losses", value=f"**{user[7]}**", inline=True)
        
        await interaction.response.send_message(embed=embed)
    except Exception as e:
        print(f"Error in stats: {e}")
        await interaction.response.send_message("❌ Error fetching stats. Try again!", ephemeral=True)

@tree.command(name="hint", description="Get a hint for scrambled words (costs 5 XP)")
async def hint(interaction):
    """Reveal hint for scrambled word"""
    global current_challenge, challenge_type
    
    if challenge_type != 'scrambled' or current_challenge is None:
        await interaction.response.send_message("❌ No scrambled word challenge active!", ephemeral=True)
        return
    
    user = get_user(interaction.user.id)
    if not user or user[3] < 10:
        await interaction.response.send_message("❌ Not enough XP for a hint (costs 10 XP)", ephemeral=True)
        return
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE users SET xp = xp - 10 WHERE discord_id = %s", (interaction.user.id,))
    conn.commit()
    cur.close()
    conn.close()

    _, solution = current_challenge
    hint_text = solution[:3] + "*" * (len(solution) - 3)
    await interaction.response.send_message(f"💡 **Hint:** {hint_text}", ephemeral=True)

@tree.command(name="bet", description="Bet XP for double (50% chance)")
async def bet(interaction, amount: int):
    """Gamble XP for double reward"""
    user = get_user(interaction.user.id)
    if not user or user[3] < amount:
        await interaction.response.send_message("❌ Not enough XP to bet!", ephemeral=True)
        return
    
    if amount < 10:
        await interaction.response.send_message("❌ Minimum bet is 10 XP", ephemeral=True)
        return
    
    if amount > 500:
        await interaction.response.send_message("❌ Maximum bet is 500 XP", ephemeral=True)
        return
    
    won = random.random() < 0.5
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    if won:
        cur.execute("UPDATE users SET xp = xp + %s WHERE discord_id = %s", (amount, interaction.user.id))
        message = f"🎰 **JACKPOT!** Won {amount} XP! Total: **+{amount}** 💰"
    else:
        cur.execute("UPDATE users SET xp = xp - %s WHERE discord_id = %s", (amount, interaction.user.id))
        message = f"😢 **LOST!** Lost {amount} XP... Better luck next time! 💔"
    
    conn.commit()
    cur.close()
    conn.close()
    
    await interaction.response.send_message(message, ephemeral=True)

@tree.command(name="mystery_box", description="Open a mystery box (costs 20 XP)")
async def mystery_box(interaction):
    """Open mystery box - random XP reward"""
    user = get_user(interaction.user.id)
    if not user or user[3] < 20:
        await interaction.response.send_message("❌ Need 20 XP to open mystery box", ephemeral=True)
        return
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("UPDATE users SET xp = xp - 20 WHERE discord_id = %s", (interaction.user.id,))
    
    reward = random.choice([5, 10, 15, 20, 25])
    cur.execute("UPDATE users SET xp = xp + %s WHERE discord_id = %s", (reward, interaction.user.id))
    conn.commit()
    cur.close()
    conn.close()
    
    if reward >= 25:
        await interaction.response.send_message(f"🎁✨ **LEGENDARY!** Won **{reward} XP**! 🌟✨")
    elif reward >= 20:
        await interaction.response.send_message(f"🎁 **RARE!** Won **{reward} XP**! 🎉")
    else:
        await interaction.response.send_message(f"📦 Got **{reward} XP**", ephemeral=True)

@tree.command(name="xp_boost", description="Activate 2-hour XP boost (costs 100 XP)")
async def xp_boost(interaction):
    """Activate temporary XP boost"""
    user = get_user(interaction.user.id)
    if not user or user[3] < 100:
        await interaction.response.send_message("❌ Need 100 XP for boost", ephemeral=True)
        return
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("UPDATE users SET xp = xp - 100 WHERE discord_id = %s", (interaction.user.id,))
    
    expires_at = datetime.now() + timedelta(hours=2)
    cur.execute("""
        INSERT INTO perks (discord_id, perk_name, active, expires_at)
        VALUES (%s, 'xp_boost', TRUE, %s)
    """, (interaction.user.id, expires_at))
    
    conn.commit()
    cur.close()
    conn.close()
    
    await interaction.response.send_message("⚡ **XP Boost Active!** 2x XP for 2 hours! ⚡", ephemeral=True)

@tree.command(name="force_drop", description="Force a drop now (costs 50 XP)")
async def force_drop(interaction):
    """Manually trigger a challenge"""
    user = get_user(interaction.user.id)
    if not user or user[3] < 50:
        await interaction.response.send_message("❌ Need 50 XP to force a drop", ephemeral=True)
        return
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE users SET xp = xp - 50 WHERE discord_id = %s", (interaction.user.id,))
    conn.commit()
    cur.close()
    conn.close()
    
    global current_challenge, claimed, challenge_type, challenge_difficulty
    challenge_data, challenge_type = generate_challenge()
    claimed = False
    current_challenge = challenge_data
    
    embed = discord.Embed(title="⚡ FORCED DROP ⚡", color=0xFF6B6B)
    
    if isinstance(challenge_data, tuple):
        if challenge_type == 'trivia':
            question, _ = challenge_data
            embed.description = f"**{question}**"
        elif challenge_type == 'math':
            problem, _ = challenge_data
            embed.description = f"**Solve: {problem}**"
        elif challenge_type == 'scrambled':
            scrambled_word, _ = challenge_data
            embed.description = f"Unscramble: **{scrambled_word}**\nHint: Unlock hint with `/hint`"
    else:
        if challenge_type == 'sentence':
            embed.description = f"Type: **{challenge_data}**"
        elif challenge_type == 'hard_drop':
            embed.description = f"💥 HARD DROP: Type this FAST! -> **{challenge_data}**"
        elif challenge_type == 'reaction':
            embed.description = challenge_data
        else:
            embed.description = f"Type: **{challenge_data}**"
    
    embed.set_footer(text=f"Difficulty: {challenge_difficulty} | Type to win!")
    
    msg = await interaction.channel.send(embed=embed)
    
    if challenge_type == 'reaction':
        await msg.add_reaction('✅')
        global challenge_message_id
        challenge_message_id = msg.id
    
    await interaction.response.send_message("💸 Drop forced! (-50 XP)", ephemeral=True)

@tree.command(name="duel", description="Challenge someone to a typing duel")
async def duel(interaction, opponent: discord.User, wager: int = 10):
    """Challenge another user to duel"""
    if opponent == interaction.user:
        await interaction.response.send_message("❌ Can't duel yourself!", ephemeral=True)
        return
    
    user1 = get_user(interaction.user.id)
    user2 = get_user(opponent.id)
    
    if not user1 or user1[3] < wager or not user2 or user2[3] < wager:
        await interaction.response.send_message("❌ Both players need enough XP!", ephemeral=True)
        return
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO challenges (user1_id, user2_id, challenge_type, wager)
        VALUES (%s, %s, 'duel', %s)
    """, (interaction.user.id, opponent.id, wager))
    conn.commit()
    cur.close()
    conn.close()
    
    embed = discord.Embed(
        title="⚔️ DUEL CHALLENGE",
        description=f"{interaction.user.mention} challenges {opponent.mention}!",
        color=0xFF6B6B
    )
    embed.add_field(name="Wager", value=f"{wager} XP per player", inline=False)
    embed.add_field(name="Mode", value="First to 3 wins", inline=False)
    
    await interaction.response.send_message(embed=embed)

TOKEN = os.getenv("BOT_TOKEN")
if TOKEN is None:
    raise RuntimeError("BOT_TOKEN is not set in environment")

bot.run(TOKEN)
