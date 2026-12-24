// "Taeon Content": get mods and maps into the OpenArena folder without touching a file manager.
// The build copies this into pelya's project/java, which rewrites the package line.
package ws.openarena.sdl;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.Process;
import android.provider.Settings;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Enumeration;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public class TaeonContent extends Activity
{
	// EntityPlus comes from its authors' own GitHub release
	static final String EP_URL = "https://github.com/TheEnginesOfCreation/EntityPlus/releases/download/1.1.11/entityplus-1.1.11.zip";
	static final String EP_SHA256 = "175f141d37383fad545fab097cc70b341ce9765dcbb2b57104b562e24fe7d2bc";
	// ModDB turns automated downloads away, so these open in the browser
	static final String TDC_URL = "https://www.moddb.com/mods/the-dark-conjunction/downloads/the-conjunction-10";
	static final String MAPS_URL = "https://lvlworld.com";
	static final String NEXT_MOD = "taeon_next_mod.txt";

	private LinearLayout list;
	private TextView status;
	private boolean busy;

	static File gameFolder()
	{
		return new File(Environment.getExternalStorageDirectory(), "OpenArena");
	}

	// Called as the game starts: the mod picked with a Play button, for this one start only
	static String modArgs()
	{
		File f = new File(gameFolder(), NEXT_MOD);
		if (!f.isFile())
			return "";
		String mod = "";
		try (InputStream in = new FileInputStream(f))
		{
			byte[] b = new byte[64];
			int n = in.read(b);
			if (n > 0)
				mod = new String(b, 0, n, "UTF-8").trim();
		}
		catch (IOException e) {}
		f.delete();
		return mod.matches("[A-Za-z0-9_\\-]+") ? " +set fs_game " + mod : "";
	}

	@Override
	protected void onCreate(Bundle saved)
	{
		super.onCreate(saved);
		ScrollView scroll = new ScrollView(this);
		list = new LinearLayout(this);
		list.setOrientation(LinearLayout.VERTICAL);
		int pad = (int) (16 * getResources().getDisplayMetrics().density);
		list.setPadding(pad, pad, pad, pad);
		scroll.addView(list);
		scroll.setFitsSystemWindows(true);
		scroll.setBackgroundColor(TaeonStyle.BACK);
		getWindow().getDecorView().setBackgroundColor(TaeonStyle.BACK);
		setContentView(scroll);
		setTitle("Get custom content!");
	}

	@Override
	protected void onResume()
	{
		super.onResume();
		if (!busy)
			build();
	}

	private void text(String s, float size)
	{
		TextView t = new TextView(this);
		t.setText(s);
		t.setTextSize(size);
		t.setPadding(0, 24, 0, 8);
		TaeonStyle.text(t);
		list.addView(t);
	}

	private void button(String label, final Runnable action)
	{
		Button b = new Button(this);
		b.setText(label);
		b.setAllCaps(false);
		b.setOnClickListener(new View.OnClickListener() {
			public void onClick(View v) { if (!busy) action.run(); }
		});
		TaeonStyle.terminal(b);
		list.addView(b);
	}

	private void open(String url)
	{
		try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))); }
		catch (Exception e) { say("No browser found for " + url); }
	}

	private void say(final String s)
	{
		runOnUiThread(new Runnable() { public void run() { status.setText(s); } });
	}

	private void build()
	{
		list.removeAllViews();
		status = new TextView(this);
		status.setTextSize(16);
		TaeonStyle.text(status);
		list.addView(status);

		if (android.os.Build.VERSION.SDK_INT >= 30 && !Environment.isExternalStorageManager())
		{
			status.setText("Taeon needs \"All files access\" to install things into the OpenArena folder.");
			button("Allow it", new Runnable() { public void run() {
				startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
						Uri.parse("package:" + getPackageName())));
			}});
			return;
		}

		text("Top Hits", 22);
		text("EntityPlus: single-player mod by Eraser and contributors, with a fix that makes its example map work in OpenArena.", 14);
		button("Install EntityPlus (6 MB, from GitHub)", new Runnable() { public void run() { installEntityPlus(); } });
		text("The Dark Conjunction: total conversion by ACE Team, 137 MB. Download it on ModDB, come back, and install it below.", 14);
		button("Open its ModDB page", new Runnable() { public void run() { open(TDC_URL); } });

		text("Maps", 22);
		text("Some Quake III maps use textures OpenArena does not have.", 14);
		button("Get maps (LvL World)", new Runnable() { public void run() { open(MAPS_URL); } });

		text("Install from your Download folder", 22);
		File[] files = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).listFiles();
		int found = 0;
		if (files != null)
		{
			Arrays.sort(files);
			for (final File f : files)
			{
				String n = f.getName().toLowerCase(Locale.ROOT);
				if (!f.isFile() || !(n.endsWith(".zip") || n.endsWith(".pk3")))
					continue;
				found++;
				button(f.getName(), new Runnable() { public void run() { installFile(f); } });
			}
		}
		if (found == 0)
			text("No .zip or .pk3 files there yet.", 14);

		text("Play", 22);
		button("OpenArena", new Runnable() { public void run() { play(""); } });
		File[] dirs = gameFolder().listFiles();
		if (dirs != null)
		{
			Arrays.sort(dirs);
			for (final File d : dirs)
				if (d.isDirectory() && !d.getName().equals("baseoa") && hasPk3(d))
					button(d.getName(), new Runnable() { public void run() { play(d.getName()); } });
		}
	}

	private static boolean hasPk3(File dir)
	{
		String[] names = dir.list();
		if (names != null)
			for (String n : names)
				if (n.toLowerCase(Locale.ROOT).endsWith(".pk3"))
					return true;
		return false;
	}

	private void play(String mod)
	{
		File f = new File(gameFolder(), NEXT_MOD);
		try (OutputStream out = new FileOutputStream(f))
		{
			out.write(mod.getBytes("UTF-8"));
		}
		catch (IOException e)
		{
			say("Could not write to the OpenArena folder: " + e.getMessage());
			return;
		}
		// the game reads its mod only as it starts, so a running one has to close
		ActivityManager am = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
		for (ActivityManager.RunningAppProcessInfo p : am.getRunningAppProcesses())
			if (p.processName.equals(getPackageName()))
				Process.killProcess(p.pid);
		status.postDelayed(new Runnable() { public void run() {
			startActivity(new Intent().setClassName(getPackageName(), getPackageName() + ".MainActivity")
					.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
		}}, 700);
	}

	interface Job { String run() throws Exception; }

	private void work(final String doing, final Job job)
	{
		busy = true;
		status.setText(doing);
		((ScrollView) list.getParent()).smoothScrollTo(0, 0);
		new Thread() { public void run() {
			String result;
			try { result = job.run(); }
			catch (Exception e) { result = "That did not work: " + e.getMessage(); }
			final String done = result;
			runOnUiThread(new Runnable() { public void run() {
				busy = false;
				build();
				status.setText(done);
				((ScrollView) list.getParent()).smoothScrollTo(0, 0);
			}});
		}}.start();
	}

	private void installEntityPlus()
	{
		work("Downloading EntityPlus...", new Job() { public String run() throws Exception {
			File zip = new File(getCacheDir(), "entityplus.zip");
			HttpURLConnection c = (HttpURLConnection) new URL(EP_URL).openConnection();
			c.setConnectTimeout(15000);
			c.setReadTimeout(30000);
			MessageDigest sha = MessageDigest.getInstance("SHA-256");
			try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(zip))
			{
				byte[] b = new byte[65536];
				for (int n; (n = in.read(b)) > 0; )
				{
					out.write(b, 0, n);
					sha.update(b, 0, n);
				}
			}
			StringBuilder hex = new StringBuilder();
			for (byte x : sha.digest())
				hex.append(String.format("%02x", x & 255));
			if (!hex.toString().equals(EP_SHA256))
				throw new IOException("the download is not the expected file");
			say("Installing EntityPlus...");
			unpack(zip);
			zip.delete();
			try (InputStream in = getAssets().open("entityplus-fix.pk3"))
			{
				write(in, new File(gameFolder(), "EntityPlus/pak1_openarena.pk3"));
			}
			return "EntityPlus is installed. Press Play > EntityPlus below.";
		}});
	}

	private void installFile(final File f)
	{
		work("Installing " + f.getName() + "...", new Job() { public String run() throws Exception {
			if (f.getName().toLowerCase(Locale.ROOT).endsWith(".pk3"))
			{
				try (InputStream in = new FileInputStream(f))
				{
					write(in, new File(gameFolder(), "baseoa/" + f.getName()));
				}
				return f.getName() + " is in baseoa.";
			}
			return "Installed into: " + unpack(f);
		}});
	}

	// A zip's pk3 files say where the mod is: the folder around them keeps its name, loose ones go to baseoa
	private String unpack(File file) throws IOException
	{
		Set<String> into = new LinkedHashSet<String>();
		try (ZipFile zip = new ZipFile(file))
		{
			Set<String> roots = new LinkedHashSet<String>();
			for (Enumeration<? extends ZipEntry> e = zip.entries(); e.hasMoreElements(); )
			{
				String n = e.nextElement().getName().replace('\\', '/');
				if (n.toLowerCase(Locale.ROOT).endsWith(".pk3"))
					roots.add(n.substring(0, n.lastIndexOf('/') + 1));
			}
			if (roots.isEmpty())
				throw new IOException("there is no .pk3 inside");
			String base = gameFolder().getCanonicalPath() + File.separator;
			for (String root : roots)
			{
				String name = root.isEmpty() ? "baseoa" : new File(root).getName();
				if (name.equalsIgnoreCase("baseq3"))
					name = "baseoa";
				for (Enumeration<? extends ZipEntry> e = zip.entries(); e.hasMoreElements(); )
				{
					ZipEntry entry = e.nextElement();
					String n = entry.getName().replace('\\', '/');
					if (entry.isDirectory() || !n.startsWith(root))
						continue;
					if (root.isEmpty() && (n.indexOf('/') >= 0 || !n.toLowerCase(Locale.ROOT).endsWith(".pk3")))
						continue;
					File out = new File(gameFolder(), name + "/" + n.substring(root.length()));
					if (!out.getCanonicalPath().startsWith(base))
						throw new IOException("the zip tries to write outside the OpenArena folder");
					try (InputStream in = zip.getInputStream(entry))
					{
						write(in, out);
					}
				}
				into.add(name);
			}
		}
		return into.toString().replaceAll("[\\[\\]]", "");
	}

	// Never loses a file: a different one already there is kept beside the new one as .bak
	private static void write(InputStream in, File to) throws IOException
	{
		to.getParentFile().mkdirs();
		File part = new File(to.getPath() + ".part");
		try (OutputStream out = new FileOutputStream(part))
		{
			byte[] b = new byte[65536];
			for (int n; (n = in.read(b)) > 0; )
				out.write(b, 0, n);
		}
		File backup = new File(to.getPath() + ".bak");
		if (to.exists() && to.length() != part.length() && !backup.exists())
			to.renameTo(backup);
		if (!part.renameTo(to))
			throw new IOException("could not save " + to.getName());
	}
}
