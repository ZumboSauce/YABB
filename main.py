from __future__ import annotations
import discord
from discord.ext import commands
from game import Game
from dotenv import load_dotenv
import os

load_dotenv()

def get_game_id( user: discord.Member ):
    roles = [ int(role.name[5:]) for role in user.roles if role.name.startswith( "game-" )]
    return roles[0]


GAMES: dict[ int, Game ] = {}

intents = discord.Intents.default();
intents.message_content = True

bot = commands.Bot( command_prefix = '/', intents = intents )

@bot.event
async def on_ready():
    print(f'We have logged in as {bot.user}')

@bot.command()
async def create_game( ctx: commands.Context ):
    game = Game( ctx )
    GAMES[ ctx.author.id ] = game
    await game.create_party( ctx )

@bot.command()
async def confirm( ctx: commands.Context ):
    await GAMES[ ctx.author.id ].confirm_party()

@bot.command()
async def night( ctx: commands.Context ):
    await GAMES[ ctx.author.id ].night()

@bot.command()
async def day( ctx: commands.Context ):
    await GAMES[ ctx.author.id ].day()

@bot.command()
async def kill( ctx: commands.Context, id: str ):
    if ctx.guild is not None:
        cat = discord.utils.get( ctx.guild.categories, name=f"game-{id}" )
        if cat is None:
            await ctx.reply( "Bro seeing things fr fr" )
            return

        for channel in cat.channels:
            await channel.delete()
        await cat.delete()
        GAMES.pop( int(id), 0 )

@bot.command()
async def invite( ctx: commands.Context, tgt: discord.Member | discord.User):
    if isinstance( tgt, discord.Member ) and isinstance( ctx.author, discord.Member ):
        if ctx.author.voice and ctx.author.voice.channel and isinstance( ctx.author.voice.channel, discord.VoiceChannel ):
            await GAMES[ get_game_id(ctx.author) ].invite( ctx.author, tgt, ctx.author.voice.channel )
        else:
            await ctx.reply( "Not in a valid voice channel" )

@bot.command()
async def join( ctx: commands.Context, vc_name: str ):
    if isinstance( ctx.author, discord.Member ):
        await GAMES[ get_game_id(ctx.author) ].join( ctx, vc_name )

#@bot.command()
#async def join( ctx, commands. )

api_key = os.getenv("DISCORD_API_KEY")

if api_key:
    bot.run( api_key )
else:
    print( "API Key not found." )
