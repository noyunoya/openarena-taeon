/*
cl_touch.c - Xash3D-style touch controls for OpenArena:Taeon, step 1

The behaviour follows engine/client/input/in_touch.c from Xash3D FWGS (https://github.com/FWGS/xash3d-fwgs),
"touchscreen support prototype", Copyright (C) 2015-2018 mittorn: a finger is offered to the buttons first, the left
half of the screen is a stick that starts wherever the finger lands, the right half turns the view, and a finger on a
right-hand button turns the view too.  This file is our own C for the Quake III engine.

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later
version.  It is distributed WITHOUT ANY WARRANTY; see the GNU General Public License for more details.

in_touchLayout 0: pelya's controls, as before.  1: these.  Menus are tapped as before either way.
*/
#include "client.h"
#ifdef __ANDROID__
#include <SDL_screenkeyboard.h>
#endif

#define TOUCH_FINGERS 6

enum { B_FIRE, B_JUMP, B_CROUCH, B_NEXT, B_PREV, B_MENU, B_COUNT };

typedef struct {
	const char *label;
	float x, y, r;		// centre and radius in screen heights; a negative x or y counts from the right or bottom
} touchButton_t;

static const touchButton_t buttons[B_COUNT] = {
	{ "FIRE",   -0.24f, -0.43f, 0.12f },
	{ "JUMP",   -0.22f, -0.20f, 0.09f },
	{ "DUCK",   -0.47f, -0.20f, 0.09f },
	{ "NEXT",   -0.11f, -0.68f, 0.07f },
	{ "PREV",   -0.29f, -0.68f, 0.07f },
	{ "MENU",    0.08f,  0.08f, 0.055f },
};

typedef struct {
	qboolean	down;
	qboolean	moves, looks;
	int			button;			// -1 for none
	int			startX, startY, x, y;
} finger_t;

static finger_t	fingers[TOUCH_FINGERS];
static float	lookYaw, lookPitch;			// turned since the last user command
static int		pressed[B_COUNT];			// kept until a user command has seen it, so a quick tap still counts
static qboolean	wasActive;

static cvar_t	*in_touchLayout;
static cvar_t	*in_touchYaw, *in_touchPitch, *in_touchStick;

static void CL_TouchCvars( void ) {
	if ( in_touchLayout ) {
		return;
	}
	in_touchLayout = Cvar_Get( "in_touchLayout", "0", CVAR_ARCHIVE );
	in_touchYaw = Cvar_Get( "in_touchYaw", "200", CVAR_ARCHIVE );		// degrees for a drag across the screen
	in_touchPitch = Cvar_Get( "in_touchPitch", "90", CVAR_ARCHIVE );	// degrees for a drag down the screen
	in_touchStick = Cvar_Get( "in_touchStick", "0.13", CVAR_ARCHIVE );	// the stick's reach, in screen heights
}

qboolean CL_TouchActive( void ) {
	CL_TouchCvars();
	return in_touchLayout->integer && clc.state == CA_ACTIVE && !( Key_GetCatcher() & ~KEYCATCH_CGAME );
}

static void CL_TouchCentre( int b, float *x, float *y, float *r ) {
	float h = cls.glconfig.vidHeight;

	*x = buttons[b].x * h + ( buttons[b].x < 0 ? cls.glconfig.vidWidth : 0 );
	*y = buttons[b].y * h + ( buttons[b].y < 0 ? h : 0 );
	*r = buttons[b].r * h;
}

static int CL_TouchButtonAt( int x, int y ) {
	int		b;
	float	cx, cy, r;

	for ( b = 0; b < B_COUNT; b++ ) {
		CL_TouchCentre( b, &cx, &cy, &r );
		r *= 1.15f;		// thumbs are not exact
		if ( ( x - cx ) * ( x - cx ) + ( y - cy ) * ( y - cy ) <= r * r ) {
			return b;
		}
	}
	return -1;
}

static void CL_TouchPress( finger_t *f, int x, int y ) {
	int		i;

	f->down = qtrue;
	f->startX = f->x = x;
	f->startY = f->y = y;
	f->button = CL_TouchButtonAt( x, y );
	f->looks = x >= cls.glconfig.vidWidth / 2;
	f->moves = f->button < 0 && !f->looks;
	for ( i = 0; i < TOUCH_FINGERS; i++ ) {		// one stick and one look finger at a time
		if ( &fingers[i] != f && fingers[i].down ) {
			if ( fingers[i].moves ) f->moves = qfalse;
			if ( fingers[i].looks ) f->looks = qfalse;
		}
	}
	if ( f->button < 0 ) {
		return;
	}
	pressed[f->button]++;
	if ( f->button == B_NEXT ) {
		Cbuf_AddText( "weapnext\n" );
	} else if ( f->button == B_PREV ) {
		Cbuf_AddText( "weapprev\n" );
	} else if ( f->button == B_MENU ) {
		Com_QueueEvent( 0, SE_KEY, K_ESCAPE, qtrue, 0, NULL );
		Com_QueueEvent( 0, SE_KEY, K_ESCAPE, qfalse, 0, NULL );
	}
}

/*
One finger, once a frame.  down stays true while it touches the screen; tapped says it touched at some point since the
last call, so a tap shorter than a frame is not lost.
*/
void CL_TouchPointer( int id, int x, int y, qboolean down, qboolean tapped ) {
	finger_t	*f;

	if ( id < 0 || id >= TOUCH_FINGERS || !CL_TouchActive() ) {
		return;
	}
	f = &fingers[id];
	if ( !f->down ) {
		if ( down || tapped ) {
			CL_TouchPress( f, x, y );
		}
	} else if ( down ) {
		if ( f->looks ) {
			lookYaw -= (float)( x - f->x ) / cls.glconfig.vidWidth * in_touchYaw->value;
			lookPitch += (float)( y - f->y ) / cls.glconfig.vidHeight * in_touchPitch->value;
		}
		f->x = x;
		f->y = y;
	}
	if ( !down ) {
		f->down = qfalse;
	}
}

/* every frame: put pelya's buttons away while ours are up, and bring them back after */
void CL_TouchUpdate( void ) {
	qboolean active = CL_TouchActive();

	if ( active == wasActive ) {
		return;
	}
	wasActive = active;
	Com_Memset( fingers, 0, sizeof( fingers ) );
	Com_Memset( pressed, 0, sizeof( pressed ) );
	lookYaw = lookPitch = 0;
#ifdef __ANDROID__
	SDL_ANDROID_SetScreenKeyboardShown( !active );
#endif
	if ( active ) {
		// pelya's controls may have left the crosshair under a finger: back to the middle
		Com_QueueEvent( 0, SE_MOUSE, cls.glconfig.vidWidth / 2, cls.glconfig.vidHeight / 2, 0, NULL );
	}
}

static qboolean CL_TouchHeld( int b ) {
	int i;

	if ( pressed[b] ) {
		return qtrue;
	}
	for ( i = 0; i < TOUCH_FINGERS; i++ ) {
		if ( fingers[i].down && fingers[i].button == b ) {
			return qtrue;
		}
	}
	return qfalse;
}

/* into the user command, after the keyboard and joystick have had their say */
void CL_TouchMove( usercmd_t *cmd ) {
	int		i;
	float	side, forward, length, reach;

	if ( !CL_TouchActive() ) {
		return;
	}
	cl.viewangles[YAW] += lookYaw;
	cl.viewangles[PITCH] += lookPitch;
	lookYaw = lookPitch = 0;

	reach = in_touchStick->value * cls.glconfig.vidHeight;
	for ( i = 0; i < TOUCH_FINGERS; i++ ) {
		if ( !fingers[i].down || !fingers[i].moves || reach <= 0 ) {
			continue;
		}
		side = ( fingers[i].x - fingers[i].startX ) / reach;
		forward = ( fingers[i].startY - fingers[i].y ) / reach;
		length = sqrt( side * side + forward * forward );
		if ( length < 0.15f ) {		// resting thumb
			continue;
		}
		if ( length > 1 ) {
			side /= length;
			forward /= length;
			length = 1;
		}
		cmd->rightmove = ClampChar( cmd->rightmove + (int)( side * 127 ) );
		cmd->forwardmove = ClampChar( cmd->forwardmove + (int)( forward * 127 ) );
		if ( length < 0.5f ) {
			cmd->buttons |= BUTTON_WALKING;
		}
	}
	if ( CL_TouchHeld( B_FIRE ) ) cmd->buttons |= BUTTON_ATTACK | BUTTON_ANY;
	if ( CL_TouchHeld( B_JUMP ) ) cmd->upmove = 127;
	if ( CL_TouchHeld( B_CROUCH ) ) cmd->upmove = -127;
	Com_Memset( pressed, 0, sizeof( pressed ) );
}

static void CL_TouchDisc( float cx, float cy, float r, const vec4_t colour ) {
	int		i;
	float	strip = r / 8, dy, half;

	re.SetColor( colour );
	for ( i = -8; i < 8; i++ ) {
		dy = ( i + 0.5f ) * strip;
		half = sqrt( r * r - dy * dy );
		re.DrawStretchPic( cx - half, cy + i * strip, half * 2, strip, 0, 0, 0, 0, cls.whiteShader );
	}
}

static void CL_TouchText( float cx, float cy, float size, const char *s ) {
	static const vec4_t	white = { 0.85f, 1.0f, 0.8f, 0.85f };
	float	x = cx - strlen( s ) * size / 2;

	re.SetColor( white );
	for ( ; *s; s++, x += size ) {
		int ch = *s & 255;
		float row = ( ch >> 4 ) * 0.0625f, col = ( ch & 15 ) * 0.0625f;

		re.DrawStretchPic( x, cy - size / 2, size, size, col, row, col + 0.0625f, row + 0.0625f, cls.charSetShader );
	}
}

void CL_TouchDraw( void ) {
	static const vec4_t	idle = { 0.19f, 0.54f, 0.16f, 0.30f };
	static const vec4_t	held = { 0.45f, 0.90f, 0.30f, 0.55f };
	int		b, i;
	float	x, y, r, reach, dx, dy, length;

	if ( !CL_TouchActive() ) {
		return;
	}
	for ( b = 0; b < B_COUNT; b++ ) {
		CL_TouchCentre( b, &x, &y, &r );
		CL_TouchDisc( x, y, r, CL_TouchHeld( b ) ? held : idle );
		CL_TouchText( x, y, r * 0.38f, buttons[b].label );
	}
	reach = in_touchStick->value * cls.glconfig.vidHeight;
	for ( i = 0; i < TOUCH_FINGERS; i++ ) {
		if ( !fingers[i].down || !fingers[i].moves ) {
			continue;
		}
		dx = fingers[i].x - fingers[i].startX;
		dy = fingers[i].y - fingers[i].startY;
		length = sqrt( dx * dx + dy * dy );
		if ( length > reach ) {
			dx *= reach / length;
			dy *= reach / length;
		}
		CL_TouchDisc( fingers[i].startX, fingers[i].startY, reach, idle );
		CL_TouchDisc( fingers[i].startX + dx, fingers[i].startY + dy, reach * 0.4f, held );
	}
	re.SetColor( NULL );
}
