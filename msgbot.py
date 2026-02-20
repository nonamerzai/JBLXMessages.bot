import discord
from discord.ext import commands
from discord import app_commands
import sqlite3
import os
# =========================
# CONFIG (EDIT THESE)
# =========================
TOKEN = os.getenv("DISCORD_TOKEN")
print("Token loaded:", "YES" if TOKEN else "NO")
GUILD_ID = 1473334353252847850  # Your server ID

TRACK_CHANNEL_IDS = {
    1473334355211456544,  # Channel 1 ID
    1473348717653393592   # Channel 2 ID
}

MILESTONE_ROLES = {
    1000:   1473364666339033202,
    5000:   1473394994336239678,
    10000:  1473395274255831262,
    15000:  1473395523288567928,
    20000:  1473395741199306834,
    40000:  1473395875186348032,
    60000:  1473396060671184957,
    80000:  1473396406839410883,
    100000: 1473579890921181226,
    150000: 1473496635031031920,
}

# =========================
# BOT SETUP
# =========================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# =========================
# DATABASE
# =========================
db = sqlite3.connect("message_counts.db")
cur = db.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS counts (
    guild_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    msg_count INTEGER NOT NULL,
    PRIMARY KEY (guild_id, user_id)
)
""")
db.commit()

def increment_count(guild_id: int, user_id: int) -> int:
    cur.execute("""
    INSERT INTO counts (guild_id, user_id, msg_count)
    VALUES (?, ?, 1)
    ON CONFLICT(guild_id, user_id)
    DO UPDATE SET msg_count = msg_count + 1
    """, (guild_id, user_id))
    db.commit()

    cur.execute("""
    SELECT msg_count FROM counts
    WHERE guild_id = ? AND user_id = ?
    """, (guild_id, user_id))
    return cur.fetchone()[0]

def get_count(guild_id: int, user_id: int) -> int:
    cur.execute("""
    SELECT msg_count FROM counts
    WHERE guild_id = ? AND user_id = ?
    """, (guild_id, user_id))
    row = cur.fetchone()
    return row[0] if row else 0

def get_leaderboard(guild_id: int, limit=10):
    cur.execute("""
    SELECT user_id, msg_count FROM counts
    WHERE guild_id = ?
    ORDER BY msg_count DESC
    LIMIT ?
    """, (guild_id, limit))
    return cur.fetchall()

# =========================
# ROLE LOGIC
# =========================
def milestones_reached(count: int):
    return [m for m in MILESTONE_ROLES if count >= m]

@bot.event
async def on_ready():
    await tree.sync(guild=discord.Object(id=GUILD_ID))
    print(f"Logged in as {bot.user}")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if not message.guild or message.guild.id != GUILD_ID:
        return

    if message.channel.id not in TRACK_CHANNEL_IDS:
        return

    new_count = increment_count(message.guild.id, message.author.id)

    reached = milestones_reached(new_count)
    if reached:
        member = message.guild.get_member(message.author.id)
        if member:
            member_roles = {r.id for r in member.roles}
            roles_to_add = []

            for milestone in sorted(reached):
                role_id = MILESTONE_ROLES[milestone]
                if role_id not in member_roles:
                    role = message.guild.get_role(role_id)
                    if role:
                        roles_to_add.append(role)

            if roles_to_add:
                try:
                    await member.add_roles(*roles_to_add,
                        reason=f"Reached {new_count} tracked messages"
                    )
                except discord.Forbidden:
                    print("Permission error adding roles.")

# =========================
# SLASH COMMANDS
# =========================

@tree.command(name="messages", description="Check tracked message count",
              guild=discord.Object(id=GUILD_ID))
async def messages(interaction: discord.Interaction,
                   member: discord.Member = None):

    member = member or interaction.user
    count = get_count(interaction.guild.id, member.id)

    embed = discord.Embed(
        title="📊 Message Count",
        description=f"{member.mention} has **{count:,}** tracked messages.",
        color=discord.Color.blue()
    )
    await interaction.response.send_message(embed=embed)


@tree.command(name="leaderboard", description="Top 10 message leaderboard",
              guild=discord.Object(id=GUILD_ID))
async def leaderboard(interaction: discord.Interaction):

    data = get_leaderboard(interaction.guild.id, 10)

    if not data:
        await interaction.response.send_message("No data yet.")
        return

    description = ""
    for i, (user_id, count) in enumerate(data, start=1):
        user = interaction.guild.get_member(user_id)
        name = user.mention if user else f"<@{user_id}>"
        description += f"**{i}.** {name} — {count:,} messages\n"

    embed = discord.Embed(
        title="🏆 Message Leaderboard",
        description=description,
        color=discord.Color.gold()
    )

    await interaction.response.send_message(embed=embed)

bot.run(TOKEN)