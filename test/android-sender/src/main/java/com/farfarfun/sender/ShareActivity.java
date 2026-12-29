package com.farfarfun.sender;

import android.app.Activity;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayList;

public final class ShareActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ArrayList<Uri> images = new ArrayList<>();
        try {
            images.add(createImage(2));
            images.add(createImage(3));
        } catch (IOException error) {
            throw new IllegalStateException("Cannot create fixture images", error);
        }
        Intent share = new Intent(Intent.ACTION_SEND_MULTIPLE)
                .setPackage("com.farfarfun.funfleet_client")
                .setType("image/png")
                .putParcelableArrayListExtra(Intent.EXTRA_STREAM, images)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        ClipData clips = ClipData.newRawUri("first", images.get(0));
        clips.addItem(new ClipData.Item(images.get(1)));
        share.setClipData(clips);
        startActivity(share);
        finish();
    }

    private Uri createImage(int width) throws IOException {
        ContentValues values = new ContentValues();
        values.put(MediaStore.Images.Media.DISPLAY_NAME, "sample-" + width + ".png");
        values.put(MediaStore.Images.Media.MIME_TYPE, "image/png");
        Uri uri = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values);
        if (uri == null) {
            throw new IOException("MediaStore insert failed");
        }
        Bitmap bitmap = Bitmap.createBitmap(width, 1, Bitmap.Config.ARGB_8888);
        try (OutputStream output = getContentResolver().openOutputStream(uri)) {
            if (output == null || !bitmap.compress(Bitmap.CompressFormat.PNG, 100, output)) {
                throw new IOException("PNG write failed");
            }
        }
        return uri;
    }
}
