-- PostgreSQL Setup Script
CREATE DATABASE typing_bot;

\c typing_bot;

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    discord_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255) NOT NULL,
    xp INTEGER DEFAULT 0,
    level INTEGER DEFAULT 1,
    streak INTEGER DEFAULT 0,
    total_wins INTEGER DEFAULT 0,
    total_losses INTEGER DEFAULT 0,
    perks TEXT DEFAULT '{}',
    secret_commands_unlocked BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS words (
    id SERIAL PRIMARY KEY,
    word VARCHAR(50) NOT NULL,
    difficulty INTEGER DEFAULT 1,
    used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS streaks (
    id SERIAL PRIMARY KEY,
    discord_id BIGINT UNIQUE NOT NULL REFERENCES users(discord_id),
    current_streak INTEGER DEFAULT 0,
    best_streak INTEGER DEFAULT 0,
    multiplier NUMERIC(3,2) DEFAULT 1.00
);

CREATE TABLE IF NOT EXISTS challenges (
    id SERIAL PRIMARY KEY,
    user1_id BIGINT NOT NULL REFERENCES users(discord_id),
    user2_id BIGINT REFERENCES users(discord_id),
    challenge_type VARCHAR(50),
    wager INTEGER DEFAULT 0,
    winner_id BIGINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(50),
    active BOOLEAN DEFAULT TRUE,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    top_winners TEXT
);

CREATE TABLE IF NOT EXISTS activity_log (
    id SERIAL PRIMARY KEY,
    discord_id BIGINT NOT NULL REFERENCES users(discord_id),
    channel_id BIGINT NOT NULL,
    message_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS perks (
    id SERIAL PRIMARY KEY,
    discord_id BIGINT NOT NULL REFERENCES users(discord_id),
    perk_name VARCHAR(50),
    active BOOLEAN DEFAULT TRUE,
    expires_at TIMESTAMP
);