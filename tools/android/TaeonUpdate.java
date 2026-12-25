// Which release of the game data is in the OpenArena folder, and how a newer one replaces it.
// The build copies this into pelya's project/java, which rewrites the package line.
package ws.openarena.sdl;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;

class TaeonUpdate
{
	// The last file in taeon-data.zip (tools/make_public_data.py), so it is only there once everything else is.
	// Holds the release, like "v0.0.6".  Write "keep" in it and the app never touches the data
	static final String MARKER = "baseoa/taeon-version.txt";
	static final String OLD = "taeon-old";

	// ".../releases/download/v0.0.6/taeon-data.zip" -> "v0.0.6"
	static String version(String url)
	{
		int end = url.lastIndexOf("/taeon-data.zip");
		return end < 0 ? "" : url.substring(url.lastIndexOf('/', end - 1) + 1, end);
	}

	static boolean upToDate(File folder, String url)
	{
		byte[] b = new byte[64];
		int n = 0;
		try (InputStream in = new FileInputStream(new File(folder, MARKER)))
		{
			n = in.read(b);
		}
		catch (IOException e) {}
		String have = n > 0 ? new String(b, 0, n).trim() : "";
		return have.equals("keep") || (!have.isEmpty() && have.equals(version(url)));
	}

	// An older release is all here, so a failed update can wait: play what there is, try again next time
	static boolean playable(File folder)
	{
		return new File(folder, "baseoa/zz_zombie.pk3").isFile();
	}

	// Puts a finished download in place.  A different file already there may be someone's own edit, so it is moved to
	// taeon-old, never deleted.  ".old" on the end keeps the game from loading it
	static void install(File part, File target, File folder, String url) throws IOException
	{
		if (target.exists())
		{
			File dir = new File(folder, OLD + "/before-" + version(url));
			dir.mkdirs();
			File old = new File(dir, target.getName() + ".old");
			for (int i = 2; old.exists(); i++)
				old = new File(dir, target.getName() + "." + i + ".old");
			if (!target.renameTo(old))
				throw new IOException("cannot move the old " + target.getName());
		}
		if (!part.renameTo(target))
			throw new IOException("cannot put " + target.getName() + " in place");
	}
}
