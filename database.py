import sqlite3
import hashlib
import os
from datetime import datetime
import streamlit as st

class UserDatabase:
    def __init__(self, db_path="users.db"):
        """Initialize the database connection"""
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Create users table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        email TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        last_login TIMESTAMP,
                        is_active BOOLEAN DEFAULT 1
                    )
                ''')
                
                # Create user_sessions table for tracking login sessions
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS user_sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        session_id TEXT,
                        login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        logout_time TIMESTAMP,
                        is_active BOOLEAN DEFAULT 1,
                        FOREIGN KEY (user_id) REFERENCES users (id)
                    )
                ''')
                
                # Create user_activity table for tracking user actions
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS user_activity (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        activity_type TEXT NOT NULL,
                        activity_data TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (id)
                    )
                ''')
                
                conn.commit()
                st.success("Database initialized successfully!")
                
        except Exception as e:
            st.error(f"Database initialization error: {str(e)}")
    
    def hash_password(self, password):
        """Hash password for security"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def register_user(self, username, password, email):
        """Register a new user"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if username already exists
                cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                if cursor.fetchone():
                    return False, "Username already exists"
                
                # Check if email already exists
                cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
                if cursor.fetchone():
                    return False, "Email already registered"
                
                # Hash password and insert new user
                password_hash = self.hash_password(password)
                cursor.execute(
                    "INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                    (username, password_hash, email)
                )
                
                conn.commit()
                return True, "Registration successful"
                
        except Exception as e:
            return False, f"Registration error: {str(e)}"
    
    def login_user(self, username, password):
        """Login user and update last login time"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if user exists
                cursor.execute("SELECT id, password_hash FROM users WHERE username = ? AND is_active = 1", (username,))
                user_data = cursor.fetchone()
                
                if not user_data:
                    return False, "Username not found or account inactive"
                
                user_id, stored_password_hash = user_data
                password_hash = self.hash_password(password)
                
                if stored_password_hash == password_hash:
                    # Update last login time
                    cursor.execute(
                        "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?",
                        (user_id,)
                    )
                    
                    # Create session record
                    session_id = f"session_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    cursor.execute(
                        "INSERT INTO user_sessions (user_id, session_id) VALUES (?, ?)",
                        (user_id, session_id)
                    )
                    
                    conn.commit()
                    return True, "Login successful"
                else:
                    return False, "Incorrect password"
                    
        except Exception as e:
            return False, f"Login error: {str(e)}"
    
    def logout_user(self, username):
        """Logout user and update session"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get user ID
                cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                user_data = cursor.fetchone()
                
                if user_data:
                    user_id = user_data[0]
                    
                    # Update the most recent active session
                    cursor.execute(
                        "UPDATE user_sessions SET logout_time = CURRENT_TIMESTAMP, is_active = 0 WHERE user_id = ? AND is_active = 1 ORDER BY login_time DESC LIMIT 1",
                        (user_id,)
                    )
                    
                    conn.commit()
                    return True, "Logout successful"
                else:
                    return False, "User not found"
                    
        except Exception as e:
            return False, f"Logout error: {str(e)}"
    
    def get_user_info(self, username):
        """Get user information"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute(
                    "SELECT id, username, email, created_at, last_login FROM users WHERE username = ? AND is_active = 1",
                    (username,)
                )
                
                user_data = cursor.fetchone()
                if user_data:
                    return {
                        'id': user_data[0],
                        'username': user_data[1],
                        'email': user_data[2],
                        'created_at': user_data[3],
                        'last_login': user_data[4]
                    }
                else:
                    return None
                    
        except Exception as e:
            st.error(f"Error getting user info: {str(e)}")
            return None
    
    def log_user_activity(self, username, activity_type, activity_data=None):
        """Log user activity for analytics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get user ID
                cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                user_data = cursor.fetchone()
                
                if user_data:
                    user_id = user_data[0]
                    
                    # Log activity
                    cursor.execute(
                        "INSERT INTO user_activity (user_id, activity_type, activity_data) VALUES (?, ?, ?)",
                        (user_id, activity_type, activity_data)
                    )
                    
                    conn.commit()
                    return True
                else:
                    return False
                    
        except Exception as e:
            st.error(f"Error logging activity: {str(e)}")
            return False
    
    def get_user_stats(self, username):
        """Get user statistics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get user ID
                cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                user_data = cursor.fetchone()
                
                if user_data:
                    user_id = user_data[0]
                    
                    # Get total sessions
                    cursor.execute("SELECT COUNT(*) FROM user_sessions WHERE user_id = ?", (user_id,))
                    total_sessions = cursor.fetchone()[0]
                    
                    # Get total activities
                    cursor.execute("SELECT COUNT(*) FROM user_activity WHERE user_id = ?", (user_id,))
                    total_activities = cursor.fetchone()[0]
                    
                    # Get last activity
                    cursor.execute(
                        "SELECT activity_type, timestamp FROM user_activity WHERE user_id = ? ORDER BY timestamp DESC LIMIT 1",
                        (user_id,)
                    )
                    last_activity = cursor.fetchone()
                    
                    return {
                        'total_sessions': total_sessions,
                        'total_activities': total_activities,
                        'last_activity': last_activity
                    }
                else:
                    return None
                    
        except Exception as e:
            st.error(f"Error getting user stats: {str(e)}")
            return None
    
    def delete_user(self, username):
        """Delete user account (admin function)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Soft delete - mark as inactive
                cursor.execute(
                    "UPDATE users SET is_active = 0 WHERE username = ?",
                    (username,)
                )
                
                conn.commit()
                return True, "User account deactivated"
                
        except Exception as e:
            return False, f"Error deleting user: {str(e)}"
    
    def change_password(self, username, old_password, new_password):
        """Change user password"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Verify old password
                cursor.execute("SELECT id, password_hash FROM users WHERE username = ? AND is_active = 1", (username,))
                user_data = cursor.fetchone()
                
                if not user_data:
                    return False, "User not found"
                
                user_id, stored_password_hash = user_data
                old_password_hash = self.hash_password(old_password)
                
                if stored_password_hash != old_password_hash:
                    return False, "Incorrect old password"
                
                # Update password
                new_password_hash = self.hash_password(new_password)
                cursor.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (new_password_hash, user_id)
                )
                
                conn.commit()
                return True, "Password changed successfully"
                
        except Exception as e:
            return False, f"Error changing password: {str(e)}"

# Global database instance
db = UserDatabase() 