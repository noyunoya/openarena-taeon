// The app's own screens: very dark green, with buttons and lettering like a terminal's.
// The build copies this into pelya's project/java, which rewrites the package line.
package ws.openarena.sdl;

import android.content.Context;
import android.content.Intent;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

class TaeonStyle
{
	static final int BACK = 0xFF06130A, PANEL = 0xFF0A2011, LIT = 0xFF17481F, EDGE = 0xFF2F8A2A, INK = 0xFF7CE655;

	private static int dp(Context c, int v)
	{
		return (int) (v * c.getResources().getDisplayMetrics().density);
	}

	private static GradientDrawable plate(Context c, int fill)
	{
		GradientDrawable g = new GradientDrawable();
		g.setColor(fill);
		g.setStroke(dp(c, 2), EDGE);
		g.setCornerRadius(dp(c, 2));
		return g;
	}

	static void text(TextView t)
	{
		t.setTypeface(Typeface.MONOSPACE);
		t.setTextColor(INK);
	}

	static void terminal(Button b)
	{
		Context c = b.getContext();
		StateListDrawable back = new StateListDrawable();
		back.addState(new int[] { android.R.attr.state_pressed }, plate(c, LIT));
		back.addState(new int[] { android.R.attr.state_focused }, plate(c, LIT));
		back.addState(new int[] {}, plate(c, PANEL));
		b.setBackground(back);
		b.setStateListAnimator(null);
		b.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
		b.setTextColor(INK);
		b.setTextSize(15);
		b.setGravity(Gravity.CENTER);
		b.setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10));
		if (!b.getText().toString().startsWith("> "))
			b.setText("> " + b.getText());
		LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		p.setMargins(dp(c, 8), dp(c, 5), dp(c, 8), dp(c, 5));
		b.setLayoutParams(p);
	}

	// the start screen's way into Taeon Content; the game waits until you come back
	static Button contentButton(final Context c)
	{
		Button b = new Button(c);
		b.setText("Get custom content");
		terminal(b);
		b.setOnClickListener(new View.OnClickListener() {
			public void onClick(View v)
			{
				MainActivity.holdForContent = true;
				c.startActivity(new Intent(c, TaeonContent.class));
			}
		});
		return b;
	}
}
