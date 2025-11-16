from __future__ import annotations
import discord
from discord.ext import commands
import asyncio

class Game():
################################################################################################################
#DISCORD VIEWS
################################################################################################################
    class View_Join_Party( discord.ui.View ):
        def __init__( self, storyteller: discord.User | discord.Member, players: set[discord.User | discord.Member]):
            super().__init__( timeout = None )
            self.storyteller = storyteller
            self.players = players

        def _generate_player_list( self ):
            return f"Storyteller: {self.storyteller.display_name}\nPlayers: {'\n'.join( [ p.display_name for p in self.players ] )}"

        @discord.ui.button( label = "Join" )
        async def join( self, interaction: discord.Interaction, button: discord.ui.Button ):
            if interaction.user != self.storyteller and interaction.user not in self.players:
                self.players.add( interaction.user )
                await interaction.response.edit_message( content = self._generate_player_list() )
            else:
                await interaction.response.defer()

        @discord.ui.button( label = "Unjoin" )
        async def unjoin( self, interaction: discord.Interaction, button: discord.ui.Button ):
            if interaction.user != self.storyteller and interaction.user in self.players:
                self.players.remove( interaction.user )
                await interaction.response.edit_message( content = self._generate_player_list() )
            else:
                await interaction.response.defer()

    #TODO implement early timeout (ie already got a response from someone else) 
    #View for a request to join a VC
    class View_Join_VC( discord.ui.View ):
        _JOIN_TIMEOUT: int = 15
        def __init__( self, reply: Game._RSVP_Event ):
            super().__init__( timeout = self._JOIN_TIMEOUT )
            self.reply = reply

        @discord.ui.button( label = "Invite" )
        async def invite( self, interaction: discord.Interaction, button: discord.ui.Button ):
            self.reply.accept = 1
            self.reply.set()
            await interaction.response.edit_message( content="Invite Sent!", view=None )
        
        @discord.ui.button( label = "Decline" )
        async def decline( self, interaction: discord.Interaction, button: discord.ui.Button ):
            self.reply.accept = -1
            self.reply.set()
            await interaction.response.edit_message( content="Declined!", view=None )
    
    #TODO implement early timeout
    #View for an invite to join a VC
    class View_Invite_VC( discord.ui.View ):
        _INVITE_TIMEOUT = 15
        def __init__( self, reply: Game._RSVP_Event ):
            super().__init__( timeout = self._INVITE_TIMEOUT )
            self.reply = reply

        @discord.ui.button( label = "Join" )
        async def join( self, interaction: discord.Interaction, button: discord.ui.Button ):
            self.reply.accept = 1
            self.reply.set()
            await interaction.response.edit_message( content="Joining VC!", view=None )

        @discord.ui.button( label = "Decline" )
        async def deline( self, interaction: discord.Interaction, button: discord.ui.Button ):
            self.reply.accept = -1
            self.reply.set()
            await interaction.response.edit_message( content="Declined!", view=None )
    
    ################################################################################################
    #UTILITIES
    ###############################################################################################
    
    #override asyncio.Event to add an accept/none/deny variable
    class _RSVP_Event( asyncio.Event ):
        def __init__( self ):
            super().__init__()
            self.accept: int = 0
    
    #generates mailbox PermissionOverwrite
    def _gen_mailbox_ow( self, user: discord.Member ):
        return { self.guild.default_role: discord.PermissionOverwrite( view_channel=False ), user: discord.PermissionOverwrite( view_channel=True ), self.guild.me: discord.PermissionOverwrite( view_channel=True ) }

    ################################################################################################
    #CLASS GLOBALS
    ################################################################################################
    _VOICE_CHANNELS = [ 'Laundry', 'Tavern', 'Docks', 'Cemetery', 'Outhouse', 'Brothel' ]
    _SAFE_MOVE_DEAFEN = 3

    ################################################################################################
    #FUNCTIONS
    ################################################################################################
    def __init__( self, ctx: commands.Context ):
        if isinstance( ctx.author, discord.Member ):
            self.storyteller = ctx.author
        self.players = set()
        if ctx.guild:
            self.guild = ctx.guild
        self._SLEEP_OW = { self.guild.default_role: discord.PermissionOverwrite( view_channel=False ), self.storyteller: discord.PermissionOverwrite( view_channel=True ), self.guild.me: discord.PermissionOverwrite( view_channel=True ) }
        self._TALK_OW = { self.guild.default_role: discord.PermissionOverwrite( connect=False ), self.storyteller: discord.PermissionOverwrite( connect=True ), self.guild.me: discord.PermissionOverwrite( connect=True ) }

    #Create Party
    async def create_party( self, ctx: commands.Context ):
        self.party_invite = await ctx.send( content=f"Join {self.storyteller.display_name}'s game!", view = self.View_Join_Party( self.storyteller, self.players ) )

    #Lock Party + Stage Game
    async def confirm_party( self ):
        await self.party_invite.edit( content="Sorry, party closed!", view = None )
        await self.stage_game()

    #Sets stage for the Game
    async def stage_game( self ):
        self.cat: discord.CategoryChannel = await self.guild.create_category( f"game-{self.storyteller.id}" )
        self.role = await self.guild.create_role( name=f"game-{self.storyteller.id}", hoist=False )
        await self.storyteller.add_roles( self.role )
        for p in self.players:
            await p.add_roles( self.role )
        self.square: discord.VoiceChannel = await self.cat.create_voice_channel( "Townsquare" )
        await self.cat.create_text_channel( "ERP Here" )
        for vc in self._VOICE_CHANNELS:
            #TODO custom user limit for vc
            await self.cat.create_voice_channel( vc, user_limit = 3, overwrites=self._TALK_OW )
        self.sleeps = [ ( p, await self.cat.create_voice_channel( f"{p.display_name} dreams of GummyGoo", overwrites=self._SLEEP_OW ) ) for p in self.players ]
        self.notifs = { p: await self.cat.create_text_channel( f"{p.display_name}'s mailbox", overwrites= self._gen_mailbox_ow( p ) ) for p in self.players }

    #Moves everyone to their sleep VC
    async def night( self ):
        for s in self.sleeps:
            p, vc = s
            await p.move_to(vc)
    
    #Moves everyone to Townsquare
    async def day( self ):
        for p in self.players:
            await p.move_to( self.square )

    async def safe_move( self, user: discord.Member, vc: discord.VoiceChannel ):
        if user.voice and user.voice.channel:
            await user.edit( deafen=True )
            await user.move_to( vc )
            await asyncio.sleep( self._SAFE_MOVE_DEAFEN )
            await user.edit( deafen=False )
        else:
            await self.notifs[ user ].send( "Can't move you. You're not in a VC" )
    
    #DM request to join a VC
    async def request_join( self, sender: discord.Member, vc: discord.VoiceChannel ):
        out: dict[ asyncio.Task, Game._RSVP_Event ] = {}
        log: dict[ Game._RSVP_Event, discord.Member ] = {}
        for recp in vc.members:
            reply = Game._RSVP_Event()
            log[ reply ] = recp
            out[ asyncio.create_task( reply.wait() ) ] = reply
            await self.notifs[recp].send( f"{sender.display_name} wants to join you at the {vc.name}.", view=self.View_Join_VC( reply ) )

        alpha: discord.Member| None = None

        while replies := [ task for task, inv in out.items() if not inv.is_set() ]:
            rsvp, no_rsvp = await asyncio.wait( replies, return_when=asyncio.FIRST_COMPLETED )
            for r in rsvp:
                if out[ r ].accept == 1:
                    alpha = log[ out[ r ] ]
                    break
            
            #TODO THIS WILL BREAK IF MORE THAN ONE PERSON FIX IT !!!!!
            for task in no_rsvp:
                task.cancel()

        if alpha:
            await self.invite( alpha, sender, vc )
        else:
            await self.notifs[ sender ].send( "Request denied" )

    async def invite( self, sender: discord.Member, tgt: discord.Member, vc: discord.VoiceChannel ):
        reply = Game._RSVP_Event()
        await self.notifs[ tgt ].send( f"{sender.display_name} invites you to the {vc.name}.", view=self.View_Invite_VC( reply ) )
        await reply.wait()
        if reply.accept == 1:
            await self.safe_move( tgt, vc )
        else:
            await self.notifs[ tgt ].send( f"{tgt.display_name} declined the invitation." )

    #player commmands
    async def join( self, ctx: commands.Context, name: str ):
        if isinstance( ctx.author, discord.Member ):
            vc = discord.utils.get( self.cat.channels, name=name )
            if isinstance( vc, discord.VoiceChannel ):
                if vc is None:
                    await ctx.send( "Bro wants to end up in the Forbidden City (Channel '{name}' does not exist)" )
                    return
                else:
                    if not vc.members:
                        if ctx.author.voice and ctx.author.voice.channel:
                            await ctx.author.move_to( vc )
                        else:
                            await ctx.reply( "Not in a valid voice channel" )
                    else:
                        await self.request_join( ctx.author, vc )
