CREATE DATABASE IF NOT EXISTS typing_bot;
USE typing_bot;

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
);

CREATE TABLE IF NOT EXISTS words (
    id INT PRIMARY KEY AUTO_INCREMENT,
    word VARCHAR(50) NOT NULL,
    difficulty INT DEFAULT 1,
    used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS streaks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    discord_id BIGINT UNIQUE NOT NULL,
    current_streak INT DEFAULT 0,
    best_streak INT DEFAULT 0,
    multiplier DECIMAL(3,2) DEFAULT 1.00,
    FOREIGN KEY (discord_id) REFERENCES users(discord_id)
);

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
);

CREATE TABLE IF NOT EXISTS events (
    id INT PRIMARY KEY AUTO_INCREMENT,
    event_type VARCHAR(50),
    active BOOLEAN DEFAULT TRUE,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    top_winners TEXT
);

CREATE TABLE IF NOT EXISTS activity_log (
    id INT PRIMARY KEY AUTO_INCREMENT,
    discord_id BIGINT NOT NULL,
    channel_id BIGINT NOT NULL,
    message_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (discord_id) REFERENCES users(discord_id)
);

CREATE TABLE IF NOT EXISTS perks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    discord_id BIGINT NOT NULL,
    perk_name VARCHAR(50),
    active BOOLEAN DEFAULT TRUE,
    expires_at TIMESTAMP,
    FOREIGN KEY (discord_id) REFERENCES users(discord_id)
);
