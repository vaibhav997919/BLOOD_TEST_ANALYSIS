#!/usr/bin/env python3
"""
Database Management Script for Medical AI Assistant
This script provides utilities for managing the user database.
"""

import sqlite3
import sys
import os
from datetime import datetime

def init_database():
    """Initialize the database with required tables"""
    try:
        with sqlite3.connect("users.db") as conn:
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
            
            # Create user_sessions table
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
            
            # Create user_activity table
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
            print("✅ Database initialized successfully!")
            
    except Exception as e:
        print(f"❌ Database initialization error: {str(e)}")
        return False
    
    return True

def list_users():
    """List all users in the database"""
    try:
        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, username, email, created_at, last_login, is_active 
                FROM users 
                ORDER BY created_at DESC
            ''')
            
            users = cursor.fetchall()
            
            if not users:
                print("📝 No users found in database")
                return
            
            print(f"📋 Found {len(users)} users:")
            print("-" * 80)
            print(f"{'ID':<5} {'Username':<15} {'Email':<25} {'Created':<20} {'Last Login':<20} {'Status'}")
            print("-" * 80)
            
            for user in users:
                status = "✅ Active" if user[5] else "❌ Inactive"
                last_login = user[4] if user[4] else "Never"
                print(f"{user[0]:<5} {user[1]:<15} {user[2]:<25} {user[3]:<20} {last_login:<20} {status}")
                
    except Exception as e:
        print(f"❌ Error listing users: {str(e)}")

def get_user_stats(username):
    """Get statistics for a specific user"""
    try:
        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            
            # Get user info
            cursor.execute("SELECT id, username, email, created_at, last_login FROM users WHERE username = ?", (username,))
            user_data = cursor.fetchone()
            
            if not user_data:
                print(f"❌ User '{username}' not found")
                return
            
            user_id = user_data[0]
            
            # Get session count
            cursor.execute("SELECT COUNT(*) FROM user_sessions WHERE user_id = ?", (user_id,))
            total_sessions = cursor.fetchone()[0]
            
            # Get activity count
            cursor.execute("SELECT COUNT(*) FROM user_activity WHERE user_id = ?", (user_id,))
            total_activities = cursor.fetchone()[0]
            
            # Get recent activities
            cursor.execute('''
                SELECT activity_type, activity_data, timestamp 
                FROM user_activity 
                WHERE user_id = ? 
                ORDER BY timestamp DESC 
                LIMIT 10
            ''', (user_id,))
            recent_activities = cursor.fetchall()
            
            print(f"📊 Statistics for user '{username}':")
            print(f"   User ID: {user_id}")
            print(f"   Email: {user_data[2]}")
            print(f"   Created: {user_data[3]}")
            print(f"   Last Login: {user_data[4] or 'Never'}")
            print(f"   Total Sessions: {total_sessions}")
            print(f"   Total Activities: {total_activities}")
            
            if recent_activities:
                print("\n📈 Recent Activities:")
                for activity in recent_activities:
                    print(f"   {activity[2]} - {activity[0]}: {activity[1]}")
            else:
                print("\n📈 No recent activities")
                
    except Exception as e:
        print(f"❌ Error getting user stats: {str(e)}")

def delete_user(username):
    """Delete a user account"""
    try:
        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            
            # Check if user exists
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            if not cursor.fetchone():
                print(f"❌ User '{username}' not found")
                return
            
            # Soft delete - mark as inactive
            cursor.execute("UPDATE users SET is_active = 0 WHERE username = ?", (username,))
            conn.commit()
            
            print(f"✅ User '{username}' has been deactivated")
            
    except Exception as e:
        print(f"❌ Error deleting user: {str(e)}")

def reset_database():
    """Reset the database (delete all data)"""
    try:
        # Remove the database file
        if os.path.exists("users.db"):
            os.remove("users.db")
            print("🗑️ Database file deleted")
        
        # Reinitialize
        if init_database():
            print("✅ Database reset successfully!")
        else:
            print("❌ Failed to reset database")
            
    except Exception as e:
        print(f"❌ Error resetting database: {str(e)}")

def show_help():
    """Show help information"""
    print("""
🔧 Database Management Script for Medical AI Assistant

Usage: python db_manager.py [command] [options]

Commands:
  init        - Initialize the database with required tables
  list        - List all users in the database
  stats <username> - Get statistics for a specific user
  delete <username> - Delete/deactivate a user account
  reset       - Reset the database (delete all data)
  help        - Show this help message

Examples:
  python db_manager.py init
  python db_manager.py list
  python db_manager.py stats john_doe
  python db_manager.py delete john_doe
  python db_manager.py reset
""")

def main():
    """Main function to handle command line arguments"""
    if len(sys.argv) < 2:
        show_help()
        return
    
    command = sys.argv[1].lower()
    
    if command == "init":
        init_database()
    
    elif command == "list":
        list_users()
    
    elif command == "stats":
        if len(sys.argv) < 3:
            print("❌ Please provide a username")
            print("Usage: python db_manager.py stats <username>")
        else:
            get_user_stats(sys.argv[2])
    
    elif command == "delete":
        if len(sys.argv) < 3:
            print("❌ Please provide a username")
            print("Usage: python db_manager.py delete <username>")
        else:
            delete_user(sys.argv[2])
    
    elif command == "reset":
        confirm = input("⚠️ This will delete ALL data. Are you sure? (y/N): ")
        if confirm.lower() == 'y':
            reset_database()
        else:
            print("❌ Operation cancelled")
    
    elif command == "help":
        show_help()
    
    else:
        print(f"❌ Unknown command: {command}")
        show_help()

if __name__ == "__main__":
    main() 