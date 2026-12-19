import json
import os
import time
import discord
from discord.ext import commands


class OsBenifits(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Apna Discord Owner User ID yahan daal dein
        self.owner_id = 1140926535935725711
        # 20 minutes = 1200 seconds
        self.inactivity_limit = 20 * 60
        # Har (channel_id, user_id) ka last active time track karega
        self.last_active = {}
        # Railway volume ya local storage ke liye file path
        self.data_file = "god_users.json"
        self.god_users = self.load_gods()

    def load_gods(self) -> set:
        """File se added users load karne ke liye."""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r") as f:
                    return set(json.load(f))
            except Exception:
                return set()
        return set()

    def save_gods(self):
        """Added users ko JSON file mein save karne ke liye."""
        with open(self.data_file, "w") as f:
            json.dump(list(self.god_users), f)

    def is_owner_check(self, user_id: int) -> bool:
        return user_id == self.owner_id

    @commands.command(name="addgod")
    async def add_god(self, ctx: commands.Context, target: discord.Member):
        """Kisi user ko god arrival list mein add karne ke liye (Owner only)."""
        if not self.is_owner_check(ctx.author.id):
            return await ctx.send("Yeh command sirf bot owner use kar sakta hai.")

        if target.id == self.owner_id:
            return await ctx.send("Aap (Owner) pehle se hi list mein hamesha ke liye added hain.")

        if target.id in self.god_users:
            return await ctx.send(f"**{target.display_name}** pehle se hi added hai.")

        self.god_users.add(target.id)
        self.save_gods()
        await ctx.send(f"**{target.display_name}** ko god arrival list mein add kar diya gaya hai!")

    @commands.command(name="removegod")
    async def remove_god(self, ctx: commands.Context, target: discord.Member):
        """Kisi user ko god arrival list se hatane ke liye (Owner only)."""
        if not self.is_owner_check(ctx.author.id):
            return await ctx.send("Yeh command sirf bot owner use kar sakta hai.")

        if target.id not in self.god_users:
            return await ctx.send(f"**{target.display_name}** list mein nahi hai.")

        self.god_users.remove(target.id)
        self.save_gods()
        await ctx.send(f"**{target.display_name}** ko list se hata diya gaya hai.")

    @commands.command(name="listgods")
    async def list_gods(self, ctx: commands.Context):
        """List dekhne ke liye ki kaun-kaun added hai."""
        if not self.is_owner_check(ctx.author.id):
            return await ctx.send("Yeh command sirf bot owner use kar sakta hai.")

        if not self.god_users:
            return await ctx.send("Abhi sirf **Owner** ke liye active hai. Koi aur user added nahi hai.")

        mentions = "\n".join([f"- <@{uid}>" for uid in self.god_users])
        await ctx.send(f"**Active God Users (Owner + Added):**\n- <@{self.owner_id}> (Owner)\n{mentions}")

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        # Bots aur DMs ignore karo
        if message.author.bot or not message.guild:
            return

        user_id = message.author.id
        # Sirf owner ya added god_users ke liye trigger ho
        if user_id != self.owner_id and user_id not in self.god_users:
            return

        now = time.time()
        key = (message.channel.id, user_id)
        last_time = self.last_active.get(key)

        # Last message time update karo taaki lagatar msg pe spam na ho
        self.last_active[key] = now

        # Agar pehli baar msg kiya ya 20 min se zyada gap tha
        if last_time is None or (now - last_time) >= self.inactivity_limit:
            display_name = "Harsh" if user_id == self.owner_id else message.author.display_name
            await message.channel.send(
                f"A god has arrived **{display_name}** joined the chat!"
            )


async def setup(bot):
    await bot.add_cog(OsBenifits(bot))
