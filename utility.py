import discord
from discord.ext import commands
from discord import app_commands
import json
import os

# Owner ID (Permanent access + DM Privacy Lock)
OWNER_IDS = {1140926535935725711}
ACCESS_FILE = "dm_access.json"
LOG_ROUTES_FILE = "dm_log_routes.json"


class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.dm_cache = {}
        self.authorized_users = self.load_json_set(ACCESS_FILE)
        # Format: { "target_user_id": channel_id }
        self.dm_log_channels = self.load_json_dict(LOG_ROUTES_FILE)
        # Format: { log_channel_msg_id: (target_user_id, original_dm_msg_id) }
        self.forwarded_msg_map = {}

    # 📂 JSON Storage Helpers
    def load_json_set(self, filepath: str) -> set:
        if os.path.exists(filepath):
            try:
                with open(filepath, "r") as f:
                    return {int(x) for x in json.load(f)}
            except Exception:
                return set()
        return set()

    def save_json_set(self, filepath: str, data: set):
        with open(filepath, "w") as f:
            json.dump(list(data), f)

    def load_json_dict(self, filepath: str) -> dict:
        if os.path.exists(filepath):
            try:
                with open(filepath, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_json_dict(self, filepath: str, data: dict):
        with open(filepath, "w") as f:
            json.dump(data, f)

    # 🔐 Permission & Owner Privacy Helpers (NoneType crash fixed)
    def is_owner_user(self, user_id: int) -> bool:
        bot_owner_ids = getattr(self.bot, "owner_ids", None) or set()
        return (
            user_id in OWNER_IDS
            or user_id == getattr(self.bot, "owner_id", None)
            or user_id in bot_owner_ids
        )

    def has_dm_permission(self, user_id: int) -> bool:
        return self.is_owner_user(user_id) or user_id in self.authorized_users

    def is_owner_protected(self, target_id: int, requester_id: int) -> bool:
        return self.is_owner_user(target_id) and not self.is_owner_user(requester_id)

    # 🔄 OWNER COMMAND: FORCE SYNC SLASH COMMANDS
    @commands.command(name="sync")
    async def sync_commands(self, ctx: commands.Context):
        if not self.is_owner_user(ctx.author.id):
            return
        try:
            # Current server mein instant sync + global sync
            self.bot.tree.copy_global_to(guild=ctx.guild)
            guild_synced = await self.bot.tree.sync(guild=ctx.guild)
            global_synced = await self.bot.tree.sync()
            await ctx.send(f"✅ **Synced:** `{len(guild_synced)}` server slash commands & `{len(global_synced)}` global slash commands!")
        except Exception as e:
            await ctx.send(f"⚠️ **Sync Error:** `{e}`")

    # 📢 HYBRID: SAY COMMAND
    @commands.hybrid_command(name="say", description="Execute a system text message broadcast via the application engine.")
    @app_commands.describe(message="The explicit text array to broadcast.")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def say(self, ctx: commands.Context, *, message: str):
        if ctx.interaction is None and ctx.message:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        await ctx.send(message)

    # 📩 HYBRID: DM COMMAND
    @commands.hybrid_command(name="dm", description="Transmit an isolated direct message protocol to a specified user endpoint.")
    @app_commands.describe(user="The target recipient user snowflake parameter.", message="The isolated message payload string.")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def dm(self, ctx: commands.Context, user: discord.User, *, message: str):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")
        is_slash = ctx.interaction is not None

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM module clearance.", ephemeral=is_slash)

        await ctx.defer(ephemeral=is_slash)

        try:
            await user.send(message)
            await ctx.send(f"{v} **Transmission Complete:** Message successfully routed to `{user.name}`.", ephemeral=is_slash)
        except discord.Forbidden:
            await ctx.send(f"{f_red} **Delivery Protocol Failure:** Target system endpoints for `{user.name}` are restricted or private DMs are disabled.", ephemeral=is_slash)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** Asynchronous routing exception detected: `{str(e)}`", ephemeral=is_slash)

    # 🔑 HYBRID: DM ACCESS COMMAND (Owner Only - Toggle Access)
    @commands.hybrid_command(name="dmaccess", description="Grant or revoke DM inspection and transmission clearance for a user.")
    @app_commands.describe(user="Target user to toggle DM module access.")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def dmaccess(self, ctx: commands.Context, user: discord.User):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        is_slash = ctx.interaction is not None

        is_owner = self.is_owner_user(ctx.author.id) or await self.bot.is_owner(ctx.author)
        if not is_owner:
            return await ctx.send(f"{f_red} **Authorization Failed:** Only the system owner can modify DM access permissions.", ephemeral=is_slash)

        if user.id in self.authorized_users:
            self.authorized_users.remove(user.id)
            self.save_json_set(ACCESS_FILE, self.authorized_users)
            await ctx.send(f"{f_red} **Access Revoked:** DM module clearance removed for `{user.name}` (`{user.id}`).", ephemeral=is_slash)
        else:
            self.authorized_users.add(user.id)
            self.save_json_set(ACCESS_FILE, self.authorized_users)
            await ctx.send(f"{v} **Access Granted:** DM module clearance assigned to `{user.name}` (`{user.id}`).", ephemeral=is_slash)

    # 📡 HYBRID: DMLOGHERE COMMAND (Live DM Bridge)
    @commands.hybrid_command(name="dmloghere", description="Stream live DMs from a target user into this channel and reply directly.")
    @app_commands.describe(user="The target user whose DMs to stream into this channel.")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def dmloghere(self, ctx: commands.Context, user: discord.User):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        is_slash = ctx.interaction is not None

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM bridge clearance.", ephemeral=is_slash)

        if self.is_owner_protected(user.id, ctx.author.id):
            return await ctx.send(f"{f_red} **Security Lock:** Owner DM channels are encrypted and locked from external inspection.", ephemeral=is_slash)

        if not ctx.guild:
            return await ctx.send(f"{f_red} **Invalid Context:** Run this command inside a server text channel.", ephemeral=is_slash)

        target_key = str(user.id)

        if self.dm_log_channels.get(target_key) == ctx.channel.id:
            del self.dm_log_channels[target_key]
            self.save_json_dict(LOG_ROUTES_FILE, self.dm_log_channels)
            return await ctx.send(f"{f_red} **DM Bridge Stopped:** Live DM stream for `{user.name}` disconnected from this channel.")

        self.dm_log_channels[target_key] = ctx.channel.id
        self.save_json_dict(LOG_ROUTES_FILE, self.dm_log_channels)
        await ctx.send(
            f"{v} **DM Bridge Active:** Live DMs from `{user.name}` will now stream here.\n"
            f"💡 *Tip: Reply directly to any `{user.name}:` message sent by me in this channel to send a DM reply back.*"
        )

    # 👀 HYBRID: DMPEEK COMMAND
    @commands.hybrid_command(name="dmpeek", aliases=["dmpeak"], description="Inspect recent direct message history with a target user.")
    @app_commands.describe(user="The target user whose DM history to inspect.", limit="Number of recent messages to fetch (max 50).")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def dmpeek(self, ctx: commands.Context, user: discord.User, limit: int = 45):
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")
        is_slash = ctx.interaction is not None

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM inspection clearance.", ephemeral=is_slash)

        if self.is_owner_protected(user.id, ctx.author.id):
            return await ctx.send(f"{f_red} **Security Lock:** Owner DM logs are restricted and cannot be accessed.", ephemeral=is_slash)

        limit = max(1, min(limit, 50))
        await ctx.defer(ephemeral=is_slash)

        try:
            dm_channel = user.dm_channel or await user.create_dm()
            history = [msg async for msg in dm_channel.history(limit=limit)]
            history.reverse()

            if not history:
                return await ctx.send(f"{dot} **Empty Log:** No DM history found with `{user.name}`.", ephemeral=is_slash)

            lines = []
            user_msg_map = {}
            msg_counter = 1

            for msg in history:
                content = msg.content if msg.content else "[Media / Embed]"
                if msg.attachments:
                    content += f" [Attachment: {msg.attachments[0].url}]"

                if msg.author == self.bot.user:
                    lines.append(f"**{self.bot.user.name}:** {content}")
                else:
                    lines.append(f"**{user.name}:** `{msg_counter}-` {content}")
                    user_msg_map[msg_counter] = msg
                    msg_counter += 1

            self.dm_cache[ctx.author.id] = {
                "user": user,
                "messages": user_msg_map
            }

            output = "\n".join(lines)
            header = f"📩 **DM History with `{user.name}`:**\n\n"

            if len(header + output) <= 1950:
                await ctx.send(header + output, ephemeral=is_slash)
            else:
                await ctx.send(f"📩 **DM History with `{user.name}`:**", ephemeral=is_slash)
                for i in range(0, len(output), 1900):
                    await ctx.send(output[i:i+1900], ephemeral=is_slash)

        except discord.Forbidden:
            await ctx.send(f"{f_red} **Access Error:** Unable to read DM channel for `{user.name}`.", ephemeral=is_slash)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** `{str(e)}`", ephemeral=is_slash)

    # 💬 HYBRID: REPLYDM COMMAND
    @commands.hybrid_command(name="replydm", description="Reply directly to a specific numbered message from your last dmpeek session.")
    @app_commands.describe(msg_number="The message index number shown in dmpeek.", reply_text="The reply payload to transmit.")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @app_commands.allowed_installs(guilds=True, users=True)
    async def replydm(self, ctx: commands.Context, msg_number: int, *, reply_text: str):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")
        is_slash = ctx.interaction is not None

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM transmission clearance.", ephemeral=is_slash)

        session = self.dm_cache.get(ctx.author.id)
        if not session:
            return await ctx.send(f"{dot} **Session Expired:** Run `dmpeek @user` first to load message indices.", ephemeral=is_slash)

        target_user = session["user"]
        if self.is_owner_protected(target_user.id, ctx.author.id):
            return await ctx.send(f"{f_red} **Security Lock:** Owner DMs are protected.", ephemeral=is_slash)

        target_msg = session["messages"].get(msg_number)
        if not target_msg:
            return await ctx.send(f"{f_red} **Invalid Index:** Message `{msg_number}` not found in the active session.", ephemeral=is_slash)

        await ctx.defer(ephemeral=is_slash)

        try:
            await target_msg.reply(reply_text)
            await ctx.send(f"{v} **Reply Transmitted:** Replied to `{target_user.name}` (`#{msg_number}`): *{reply_text}*", ephemeral=is_slash)
        except discord.Forbidden:
            await ctx.send(f"{f_red} **Delivery Failure:** `{target_user.name}` has DMs disabled or blocked the bot.", ephemeral=is_slash)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** `{str(e)}`", ephemeral=is_slash)

    # 🔄 LISTENER: LIVE DM INCOMING & DIRECT REPLY BRIDGE
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            if isinstance(message.channel, discord.DMChannel) and message.channel.recipient:
                recipient_id = str(message.channel.recipient.id)
                if recipient_id in self.dm_log_channels and not self.is_owner_user(message.channel.recipient.id):
                    log_channel = self.bot.get_channel(self.dm_log_channels[recipient_id])
                    if log_channel:
                        content = message.content if message.content else "[Media / Embed]"
                        await log_channel.send(f"**{self.bot.user.name} (BOT):** {content}")
            return

        # 1️⃣ CASE A: Target user ne Bot ko DM bheja -> Log channel mein forward karein
        if isinstance(message.channel, discord.DMChannel):
            sender_id = str(message.author.id)

            if self.is_owner_user(message.author.id):
                return

            if sender_id in self.dm_log_channels:
                log_channel = self.bot.get_channel(self.dm_log_channels[sender_id])
                if log_channel:
                    content = message.content if message.content else "[Media / Embed]"
                    if message.attachments:
                        urls = " ".join(att.url for att in message.attachments)
                        content += f" {urls}"

                    sent_log = await log_channel.send(f"**{message.author.name}:** {content}")
                    self.forwarded_msg_map[sent_log.id] = (message.author.id, message.id)
            return

        # 2️⃣ CASE B: Authorized user ne Log Channel mein Bot ke msg par Reply kiya -> Target ko DM bhejein
        if message.guild and message.reference and message.reference.message_id:
            ref_id = message.reference.message_id
            if ref_id in self.forwarded_msg_map:
                if not self.has_dm_permission(message.author.id):
                    return

                target_user_id, original_dm_id = self.forwarded_msg_map[ref_id]

                if self.is_owner_protected(target_user_id, message.author.id):
                    return

                try:
                    target_user = self.bot.get_user(target_user_id) or await self.bot.fetch_user(target_user_id)
                    dm_channel = target_user.dm_channel or await target_user.create_dm()

                    try:
                        orig_msg = await dm_channel.fetch_message(original_dm_id)
                        await orig_msg.reply(message.content)
                    except Exception:
                        await dm_channel.send(message.content)

                    await message.add_reaction("✅")
                except discord.Forbidden:
                    await message.channel.send(f"❌ **Delivery Failed:** `{target_user_id}` has DMs closed or blocked the bot.")
                except Exception as e:
                    await message.channel.send(f"⚠️ **Error:** `{e}`")

    # ❗ STRUCTURAL UTILITY ERROR MANAGER
    @say.error
    @dm.error
    @dmaccess.error
    @dmloghere.error
    @dmpeek.error
    @replydm.error
    async def utility_error(self, ctx: commands.Context, error: Exception):
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")
        is_slash = ctx.interaction is not None

        if isinstance(error, commands.MissingRequiredArgument):
            f_purple = getattr(self.bot, 'emojis_dict', {}).get("fire_purple", "⚠️")
            await ctx.send(f"{f_purple} **Argument Configuration Error:** The requested module execution requires additional parameters.", ephemeral=is_slash)
        else:
            await ctx.send(f"{dot} **Execution Exception Triggered:** `{str(error)}`", ephemeral=is_slash)


async def setup(bot):
    await bot.add_cog(Utility(bot))
