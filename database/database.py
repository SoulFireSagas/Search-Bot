
import motor, asyncio
import motor.motor_asyncio
import time
import pymongo, os
from config import DB_URI, DB_NAME
import logging
from datetime import datetime, timedelta

dbclient = pymongo.MongoClient(DB_URI)
database = dbclient[DB_NAME]

logging.basicConfig(level=logging.INFO)

default_verify = {
    'is_verified': False,
    'verified_time': 0,
    'verify_token': "",
    'link': ""
}

def new_user(id):
    return {
        '_id': id,
        'verify_status': {
            'is_verified': False,
            'verified_time': "",
            'verify_token': "",
            'link': ""
        }
    }

class SS_BOTZ:

    def __init__(self, DB_URI, DB_NAME):
        self.dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
        self.database = self.dbclient[DB_NAME]

        self.channel_data = self.database['channels']
        self.admins_data = self.database['admins']
        self.user_data = self.database['users']
        self.sex_data = self.database['sex']
        self.banned_user_data = self.database['banned_user']
        self.autho_user_data = self.database['autho_user']
        self.del_timer_data = self.database['del_timer']
        self.fsub_data = self.database['fsub']   
        self.rqst_fsub_data = self.database['request_forcesub']
        self.rqst_fsub_Channel_data = self.database['request_forcesub_channel']
        self.protect_content = self.database['protect_content']
        self.caption_settings = self.database['caption']
        self.button_settings = self.database['buttons']
        self.shortner_settings = self.database['shortner']
        self.tutorial_settings = self.database['tutorial']
        self.verification_settings = self.database['verification']
        self.fs_exp = self.database['forcesub_exp']


    # USER DATA
    async def present_user(self, user_id: int):
        found = await self.user_data.find_one({'_id': user_id})
        return bool(found)

    async def add_user(self, user_id: int):
        await self.user_data.insert_one({'_id': user_id})
        return

    async def full_userbase(self):
        user_docs = await self.user_data.find().to_list(length=None)
        user_ids = [doc['_id'] for doc in user_docs]
        return user_ids

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})
        return


    # ADMIN DATA
    async def admin_exist(self, admin_id: int):
        found = await self.admins_data.find_one({'_id': admin_id})
        return bool(found)

    async def add_admin(self, admin_id: int):
        if not await self.admin_exist(admin_id):
            await self.admins_data.insert_one({'_id': admin_id})
            return

    async def del_admin(self, admin_id: int):
        if await self.admin_exist(admin_id):
            await self.admins_data.delete_one({'_id': admin_id})
            return

    async def get_all_admins(self):
        users_docs = await self.admins_data.find().to_list(length=None)
        user_ids = [doc['_id'] for doc in users_docs]
        return user_ids


    # BAN USER DATA
    async def ban_user_exist(self, user_id: int):
        found = await self.banned_user_data.find_one({'_id': user_id})
        return bool(found)

    async def add_ban_user(self, user_id: int):
        if not await self.ban_user_exist(user_id):
            await self.banned_user_data.insert_one({'_id': user_id})
            return

    async def del_ban_user(self, user_id: int):
        if await self.ban_user_exist(user_id):
            await self.banned_user_data.delete_one({'_id': user_id})
            return

    async def get_ban_users(self):
        users_docs = await self.banned_user_data.find().to_list(length=None)
        user_ids = [doc['_id'] for doc in users_docs]
        return user_ids



    # AUTO DELETE TIMER SETTINGS
    async def set_del_timer(self, value: int):        
        existing = await self.del_timer_data.find_one({})
        if existing:
            await self.del_timer_data.update_one({}, {'$set': {'value': value}})
        else:
            await self.del_timer_data.insert_one({'value': value})

    async def get_del_timer(self):
        data = await self.del_timer_data.find_one({})
        if data:
            return data.get('value', 300)
        return 0

    async def get_auto_delete_status(self):
        # Check if auto-delete is enabled (True/False)
        data = await self.del_timer_data.find_one({})
        return data.get('value', 0) > 0 if data else False
    
    async def toggle_auto_delete(self, enable: bool):
        # Enable/disable auto-delete globally
        current = await self.get_del_timer()
        new_value = current if enable else 0
        await self.set_del_timer(new_value)

    # CHANNEL MANAGEMENT
    async def channel_exist(self, channel_id: int):
        found = await self.fsub_data.find_one({'_id': channel_id})
        return bool(found)

    async def add_channel(self, channel_id: int):
        if not await self.channel_exist(channel_id):
            await self.fsub_data.insert_one({'_id': channel_id})
            return

    async def rem_channel(self, channel_id: int):
        if await self.channel_exist(channel_id):
            await self.fsub_data.delete_one({'_id': channel_id})
            return

    async def show_channels(self):
        channel_docs = await self.fsub_data.find().to_list(length=None)
        channel_ids = [doc['_id'] for doc in channel_docs]
        return channel_ids
        
    # PROTECT CONTENT
    async def get_protect_content(self):
        #"""Get current protect content status (default: True)"""
        data = await self.protect_content.find_one({'_id': 'protect_content'})
        return data.get('value', True) if data else True
    
    async def set_protect_content(self, value: bool):
        #"""Update protect content setting"""
        await self.protect_content.update_one(
            {'_id': 'protect_content'},
            {'$set': {'value': value}},
            upsert=True
        )

    async def toggle_protect_content(self, enable: bool):
    # """Flip protect content status"""
        await self.protect_content.update_one(
            {'_id': 'protect_content'},
            {'$set': {'value': enable}},
            upsert=True
        )

    # CHANNEL BUTTON METHODS
    async def set_button(self, text: str, url: str):
    #"""Store button text/url (separate from toggle state)"""
        await self.button_settings.update_one(
            {'_id': 'channel_button'},
            {'$set': {'text': text, 'url': url}},
            upsert=True
        )

    async def get_button(self):
    #"""Returns button data with safe defaults"""
        data = await self.button_settings.find_one({'_id': 'channel_button'})
        if data:
            return {
                'text': data.get('text', 'Join Channel'),
                'url': data.get('url', 'https://t.me/example')
                #'enabled': data.get('enabled', False)
            }
        return {
            'text': 'Join Channel',
            'url': 'https://t.me/example'
            #'enabled': False
        }
    
    async def toggle_button(self, enable: bool):
       # """Atomic toggle operation - MUST use this exact implementation"""
        result = await self.button_settings.update_one(
            {'_id': 'channel_button'},
            {'$set': {'enabled': enable}},
            upsert=True
        )
        return result.modified_count > 0  # Returns True if update succeeded
    
    async def get_button_status(self):
        #"""Get current state with verification"""
        data = await self.button_settings.find_one({'_id': 'channel_button'})
        if not data:
            # Initialize if doesn't exist
            await self.toggle_button(False)
            return False
        return data.get('enabled', False)

    # SHORTNER CONFIG
    async def set_shortner(self, api: str, url: str):
        await self.shortner_settings.update_one(
            {'_id': 'shortner_info'},
            {'$set': {'api': api, 'url': url}},
            upsert=True
        )
    
    async def get_shortner(self):
        data = await self.shortner_settings.find_one({'_id': 'shortner_info'})
        if data:
            return {
                'api': data.get('api', 'Not Set'),
                'url': data.get('url', 'Not Set')
            }
        return {
            'api': 'Not Set',
            'url': 'Not Set'
        }
    
    async def toggle_shortner(self, enable: bool):
        result = await self.shortner_settings.update_one(
            {'_id': 'shortner_status'},
            {'$set': {'enabled': enable}},
            upsert=True
        )
        return result.modified_count > 0
    
    async def get_shortner_status(self):
        data = await self.shortner_settings.find_one({'_id': 'shortner_status'})
        if not data:
            await self.toggle_shortner(False)  # Initialize with disabled status
            return False
        return data.get('enabled', False)

    # TUT VID
    async def set_tutorial(self, url: str):
        await self.tutorial_settings.update_one(
            {'_id': 'tutorial_info'},
            {'$set': {'url': url}},  # Changed from 'value' to 'url' to match get method
            upsert=True
        )
    
    async def get_tutorial(self):
        data = await self.tutorial_settings.find_one({'_id': 'tutorial_info'})
        return data.get('url', 'https://t.me/example') if data else 'https://t.me/example'

    # CAPTION CONFIG
    async def set_custom_caption(self, caption: str):
        await self.caption_settings.update_one(
            {'_id': 'custom_caption'},
            {'$set': {'value': caption}},
            upsert=True
        )
    
    async def get_custom_caption(self):
        #"""Always returns the latest caption"""
        doc = await self.caption_settings.find_one(
            {'_id': 'custom_caption'},
            projection={'value': 1}  # Only fetch caption text
        )
        return doc['value'] if doc else None

    # For hide caption toggle
    async def toggle_hide_caption(self, enable: bool):
    # """Flip hide caption status"""
        await self.caption_settings.update_one(
            {'_id': 'hide_caption'},
            {'$set': {'value': enable}},
            upsert=True
        )

    async def get_hide_caption(self):
    # """Get current hide caption status (default: False = show captions)"""
        data = await self.caption_settings.find_one({'_id': 'hide_caption'})
        return data.get('value', False) if data else False


# Get current mode of a channel
    async def get_channel_mode(self, channel_id: int):
        data = await self.fsub_data.find_one({'_id': channel_id})
        return data.get("mode", "off") if data else "off"

    # In your database class (add these if missing)
    async def get_fsub_stats(self):
        #Count enabled/disabled force-sub channels
        enabled = 0
        channels = await self.show_channels()  # Your existing method
        
        for channel_id in channels:
            mode = await self.get_channel_mode(channel_id)  # Your existing method
            if mode == "on":
                enabled += 1
                
        return {
            'total': len(channels),
            'enabled': enabled,
            'disabled': len(channels) - enabled
        }

    # Set mode of a channel
    async def set_channel_mode(self, channel_id: int, mode: str):
        await self.fsub_data.update_one(
            {'_id': channel_id},
            {'$set': {'mode': mode}},
            upsert=True
        )

    # REQUEST FORCE-SUB MANAGEMENT

    # Add the user to the set of users for a   specific channel
    async def req_user(self, channel_id: int, user_id: int):
        try:
            await self.rqst_fsub_Channel_data.update_one(
                {'_id': int(channel_id)},
                {'$addToSet': {'user_ids': int(user_id)}},
                upsert=True
            )
        except Exception as e:
            print(f"[DB ERROR] Failed to add user to request list: {e}")


    # Method 2: Remove a user from the channel set
    async def del_req_user(self, channel_id: int, user_id: int):
        # Remove the user from the set of users for the channel
        await self.rqst_fsub_Channel_data.update_one(
            {'_id': channel_id}, 
            {'$pull': {'user_ids': user_id}}
        )

    # Check if the user exists in the set of the channel's users
    async def req_user_exist(self, channel_id: int, user_id: int):
        try:
            found = await self.rqst_fsub_Channel_data.find_one({
                '_id': int(channel_id),
                'user_ids': int(user_id)
            })
            return bool(found)
        except Exception as e:
            print(f"[DB ERROR] Failed to check request list: {e}")
            return False  


    # Method to check if a channel exists using show_channels
    async def reqChannel_exist(self, channel_id: int):
    # Get the list of all channel IDs from the database
        channel_ids = await self.show_channels()
        #print(f"All channel IDs in the database: {channel_ids}")

    # Check if the given channel_id is in the list of channel IDs
        if channel_id in channel_ids:
            #print(f"Channel {channel_id} found in the database.")
            return True
        else:
            #print(f"Channel {channel_id} NOT found in the database.")
            return False

    # FORCE SUB EXPIRY TIME DB
    async def set_fs_timer(self, value: int):        
        existing = await self.fs_exp.find_one({})
        if existing:
            await self.fs_exp.update_one({}, {'$set': {'value': value}})
        else:
            await self.fs_exp.insert_one({'value': value})

    async def get_fs_timer(self):
        data = await self.fs_exp.find_one({})
        if data:
            return data.get('value', 600)
        return 0




    # VERIFICATION MANAGEMENT
        
    async def db_verify_status(self, user_id):
        user = await self.user_data.find_one({'_id': user_id})
        if user:
            return user.get('verify_status', default_verify)
        return default_verify

    async def db_update_verify_status(self, user_id, verify):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'verify_status': verify}})

    async def get_verify_status(self, user_id):
        verify = await self.db_verify_status(user_id)
        return verify

    async def update_verify_status(self, user_id, verify_token="", is_verified=False, verified_time=0, link=""):
        current = await self.db_verify_status(user_id)
        current['verify_token'] = verify_token
        current['is_verified'] = is_verified
        current['verified_time'] = verified_time
        current['link'] = link
        await self.db_update_verify_status(user_id, current)

    # Set verify count (overwrite with new value)
    async def set_verify_count(self, user_id: int, count: int):
        await self.sex_data.update_one({'_id': user_id}, {'$set': {'verify_count': count}}, upsert=True)

    # Get verify count (default to 0 if not found)
    async def get_verify_count(self, user_id: int):
        user = await self.sex_data.find_one({'_id': user_id})
        if user:
            return user.get('verify_count', 0)
        return 0

    # Reset all users' verify counts to 0
    async def reset_all_verify_counts(self):
        await self.sex_data.update_many(
            {},
            {'$set': {'verify_count': 0}} 
        )

    # Get total verify count across all users
    async def get_total_verify_count(self):
        pipeline = [
            {"$group": {"_id": None, "total": {"$sum": "$verify_count"}}}
        ]
        result = await self.sex_data.aggregate(pipeline).to_list(length=1)
        return result[0]["total"] if result else 0

    # Verifcation enable and disable
    async def toggle_verification(self, enable: bool):
        await self.verification_settings.update_one(
            {'_id': 'hide_verification'},
            {'$set': {'value': enable}},
            upsert=True
        )

    async def verification_status(self):

        data = await self.verification_settings.find_one({'_id': 'hide_verification'})
        return data.get('value', False) if data else False

    async def set_verify_expire(self, duration: int):
        await self.verification_settings.update_one(
            {'_id': 'verify_timer'},
            {'$set': {'duration': duration}},
            upsert=True
        )
    
    async def get_verify_expire(self):
        data = await self.verification_settings.find_one({'_id': 'verify_timer'})
        return data.get('duration', 86400) if data else 86400  # Default 24 hours


db = SS_BOTZ(DB_URI, DB_NAME)
