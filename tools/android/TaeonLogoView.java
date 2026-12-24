// The loading screen's logo: it breathes, glows and catches a passing shine for as long as it is on screen.
// The build copies this into pelya's project/java, which rewrites the package line.
package ws.openarena.sdl;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BlurMaskFilter;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.os.SystemClock;
import android.widget.ImageView;

public class TaeonLogoView extends ImageView
{
	private final Paint plain = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
	private final Paint glowPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
	private final Paint shinePaint = new Paint();
	private final RectF place = new RectF();
	private Bitmap logo, glow;
	private final int[] glowOffset = new int[2];

	public TaeonLogoView(Context context)
	{
		super(context);
		shinePaint.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC_ATOP));    // only where the logo is
		glowPaint.setColor(0xFF6CFF4A);
	}

	private boolean ready()
	{
		if (logo != null)
			return true;
		Drawable d = getDrawable();
		if (!(d instanceof BitmapDrawable))
			return false;
		logo = ((BitmapDrawable) d).getBitmap();
		Paint blur = new Paint();
		blur.setMaskFilter(new BlurMaskFilter(logo.getWidth() / 28f, BlurMaskFilter.Blur.NORMAL));
		glow = logo.extractAlpha(blur, glowOffset);
		return true;
	}

	@Override
	protected void onDraw(Canvas canvas)
	{
		if (!ready())
		{
			super.onDraw(canvas);
			return;
		}
		long now = SystemClock.uptimeMillis();
		float pulse = 0.5f + 0.5f * (float) Math.sin(now / 450.0);
		float scale = Math.min(getWidth() / (float) logo.getWidth(), getHeight() / (float) logo.getHeight())
				* (0.86f + 0.05f * pulse);
		float w = logo.getWidth() * scale, h = logo.getHeight() * scale;
		float x = (getWidth() - w) / 2, y = (getHeight() - h) / 2;
		place.set(x, y, x + w, y + h);

		float gx = x + glowOffset[0] * scale, gy = y + glowOffset[1] * scale;
		glowPaint.setAlpha(60 + (int) (170 * pulse));
		canvas.drawBitmap(glow, null, new RectF(gx, gy, gx + glow.getWidth() * scale, gy + glow.getHeight() * scale), glowPaint);

		int layer = canvas.saveLayer(place, null);
		canvas.drawBitmap(logo, null, place, plain);
		float at = x - w * 0.4f + (now % 2200) / 2200f * w * 1.8f, band = w * 0.14f;
		shinePaint.setShader(new LinearGradient(at - band, y, at + band, y + band * 0.6f,
				new int[] { 0x00FFFFFF, 0xE6F2FFDC, 0x00FFFFFF }, null, Shader.TileMode.CLAMP));
		canvas.drawRect(place, shinePaint);
		canvas.restoreToCount(layer);

		postInvalidateOnAnimation();
	}
}
