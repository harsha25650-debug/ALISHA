import discord
from discord.ext import commands
from discord import app_commands
import json
import os

# Yahan apni Discord User ID daal dein (Owner ke liye permanent access)
OWNER_IDS = {1140926535935725711}  
ACCESS_FILE = "dm_access.json"

class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.dm_cache = {}
        self.authorized_users = self.load_access()

    # 📂 JSON Storage Helpers (Taaki restart ke baad bhi access save rahe)
    def load_access(self) -> set:
        if os.path.exists(ACCESS_FILE):
            try:
                with open(ACCESS_FILE, "r") as f:
                    return set(json.load(f))
            except Exception:
                return set()
        return set()

    def save_access(self):
        with open(ACCESS_FILE, "w") as f:
            json.dump(list(self.authorized_users), f)

    # 🔐 Permission Check (Owner + ?dmaccess wale log)
    def has_dm_permission(self, user_id: int) -> bool:
        return (
            user_id in OWNER_IDS
            or user_id == getattr(self.bot, "owner_id", None)
            or user_id in getattr(self.bot, "owner_ids", set())
            or user_id in self.authorized_users
        )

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

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM module clearance.", ephemeral=True)

        await ctx.defer(ephemeral=True)

        try:
            await user.send(message)
            await ctx.send(f"{v} **Transmission Complete:** Message successfully routed to `{user.name}`.", ephemeral=True)
        except discord.Forbidden:
            await ctx.send(f"{f_red} **Delivery Protocol Failure:** Target system endpoints for `{user.name}` are restricted or private DMs are disabled.", ephemeral=True)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** Asynchronous routing exception detected: `{str(e)}`", ephemeral=True)

    # 🔑 HYBRID: DM ACCESS COMMAND (Owner Only - Toggle Access)
    @commands.hybrid_command(name="dmaccess", description="Grant or revoke DM inspection and transmission clearance for a user.")
    @app_commands.describe(user="Target user to toggle DM module access.")
    async def dmaccess(self, ctx: commands.Context, user: discord.User):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")

        # Sirf Owner hi access de/hata sakta hai
        is_owner = (
            ctx.author.id in OWNER_IDS
            or ctx.author.id == getattr(self.bot, "owner_id", None)
            or ctx.author.id in getattr(self.bot, "owner_ids", set())
            or await self.bot.is_owner(ctx.author)
        )

        if not is_owner:
            return await ctx.send(f"{f_red} **Authorization Failed:** Only the system owner can modify DM access permissions.", ephemeral=True)

        if user.id in self.authorized_users:
            self.authorized_users.remove(user.id)
            self.save_access()
            await ctx.send(f"{f_red} **Access Revoked:** DM module clearance removed for `{user.name}` (`{user.id}`).", ephemeral=True)
        else:
            self.authorized_users.add(user.id)
            self.save_access()
            await ctx.send(f"{v} **Access Granted:** DM module clearance assigned to `{user.name}` (`{user.id}`).", ephemeral=True)

    # 👀 HYBRID: DMPEEK COMMAND
    @commands.hybrid_command(name="dmpeek", aliases=["dmpeak"], description="Inspect recent direct message history with a target user.")
    @app_commands.describe(user="The target user whose DM history to inspect.", limit="Number of recent messages to fetch (max 50).")
    async def dmpeek(self, ctx: commands.Context, user: discord.User, limit: int = 45):
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM inspection clearance.", ephemeral=True)

        limit = max(1, min(limit, 50))
        await ctx.defer(ephemeral=True)

        try:
            dm_channel = user.dm_channel or await user.create_dm()
            history = [msg async for msg in dm_channel.history(limit=limit)]
            history.reverse()

            if not history:
                return await ctx.send(f"{dot} **Empty Log:** No DM history found with `{user.name}`.", ephemeral=True)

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

            # Cache mein save karein taaki ?replydm kaam kare
            self.dm_cache[ctx.author.id] = {
                "user": user,
                "messages": user_msg_map
            }

            output = "\n".join(lines)
            header = f"📩 **DM History with `{user.name}`:**\n\n"

            if len(header + output) <= 1950:
                await ctx.send(header + output, ephemeral=True)
            else:
                await ctx.send(f"📩 **DM History with `{user.name}`:**", ephemeral=True)
                for i in range(0, len(output), 1900):
                    await ctx.send(output[i:i+1900], ephemeral=True)

        except discord.Forbidden:
            await ctx.send(f"{f_red} **Access Error:** Unable to read DM channel for `{user.name}`.", ephemeral=True)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** `{str(e)}`", ephemeral=True)

    # 💬 HYBRID: REPLYDM COMMAND
    @commands.hybrid_command(name="replydm", description="Reply directly to a specific numbered message from your last dmpeek session.")
    @app_commands.describe(msg_number="The message index number shown in dmpeek.", reply_text="The reply payload to transmit.")
    async def replydm(self, ctx: commands.Context, msg_number: int, *, reply_text: str):
        v = getattr(self.bot, 'emojis_dict', {}).get("verified", "✅")
        f_red = getattr(self.bot, 'emojis_dict', {}).get("fire_red_pastel", "❌")
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")

        if not self.has_dm_permission(ctx.author.id):
            return await ctx.send(f"{f_red} **Access Denied:** You do not have DM transmission clearance.", ephemeral=True)

        session = self.dm_cache.get(ctx.author.id)
        if not session:
            return await ctx.send(f"{dot} **Session Expired:** Run `dmpeek @user` first to load message indices.", ephemeral=True)

        target_user = session["user"]
        target_msg = session["messages"].get(msg_number)

        if not target_msg:
            return await ctx.send(f"{f_red} **Invalid Index:** Message `{msg_number}` not found in the active session.", ephemeral=True)

        await ctx.defer(ephemeral=True)

        try:
            await target_msg.reply(reply_text)
            await ctx.send(f"{v} **Reply Transmitted:** Replied to `{target_user.name}` (`#{msg_number}`): *{reply_text}*", ephemeral=True)
        except discord.Forbidden:
            await ctx.send(f"{f_red} **Delivery Failure:** `{target_user.name}` has DMs disabled or blocked the bot.", ephemeral=True)
        except Exception as e:
            await ctx.send(f"{dot} **Internal Operation Fault:** `{str(e)}`", ephemeral=True)

    # ❗ STRUCTURAL UTILITY ERROR MANAGER
    @say.error
    @dm.error
    @dmaccess.error
    @dmpeek.error
    @replydm.error
    async def utility_error(self, ctx: commands.Context, error: Exception):
        dot = getattr(self.bot, 'emojis_dict', {}).get("spider_red_dot", "⚠️")

        if isinstance(error, commands.MissingRequiredArgument):
            f_purple = getattr(self.bot, 'emojis_dict', {}).get("fire_purple", "⚠️")
            await ctx.send(f"{f_purple} **Argument Configuration Error:** The requested module execution requires additional parameters.", ephemeral=True)
        else:
            await ctx.send(f"{dot} **Execution Exception Triggered:** `{str(error)}`", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Utility(bot))
            
