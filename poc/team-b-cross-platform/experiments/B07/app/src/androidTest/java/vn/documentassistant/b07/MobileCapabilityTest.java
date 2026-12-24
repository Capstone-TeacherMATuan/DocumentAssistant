package vn.documentassistant.b07;

import static org.junit.Assert.*;
import android.app.Instrumentation;
import android.content.Intent;
import android.content.ContentValues;
import android.app.NotificationManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.net.Uri;
import android.provider.MediaStore;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.runner.AndroidJUnit4;
import androidx.test.rule.GrantPermissionRule;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.barcode.BarcodeScanning;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import com.google.zxing.BarcodeFormat;
import com.google.zxing.MultiFormatWriter;
import org.junit.Test;
import org.junit.Rule;
import org.junit.runner.RunWith;
import java.util.concurrent.TimeUnit;

@RunWith(AndroidJUnit4.class)
public class MobileCapabilityTest {
    @Rule public GrantPermissionRule notifications = GrantPermissionRule.grant(android.Manifest.permission.POST_NOTIFICATIONS);
    private static final String TAG="B07Evidence";
    private MainActivity launch() {
        Instrumentation i=InstrumentationRegistry.getInstrumentation();
        Intent intent=new Intent(i.getTargetContext(),MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        MainActivity activity=(MainActivity)i.startActivitySync(intent); i.waitForIdleSync(); return activity;
    }
    private Button button(View view,String label){if(view instanceof Button && ((Button)view).getText().toString().equalsIgnoreCase(label))return (Button)view;if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int x=0;x<group.getChildCount();x++){Button b=button(group.getChildAt(x),label);if(b!=null)return b;}}return null;}
    @Test public void demoLinkDecisions() {
        MainActivity a=launch();
        try {
            assertEquals("Public demo document: 123",a.linkDecision(Uri.parse("b07demo://document/public/123")));
            assertTrue(a.linkDecision(Uri.parse("b07demo://document/private/123")).startsWith("Denied:"));
            assertEquals("Invalid link",a.linkDecision(Uri.parse("b07demo://document/unknown/123")));
        } finally {a.finish();}
    }
    @Test public void locallyStoredTextCanBeReadBack() {
        Instrumentation inst=InstrumentationRegistry.getInstrumentation(); MainActivity a=launch();
        try {
            inst.runOnMainSync(()->{a.text.setText("B07 synthetic offline note");button(a.getWindow().getDecorView(),"Save text offline").performClick();a.text.setText("");button(a.getWindow().getDecorView(),"Load saved text").performClick();});
            assertEquals("B07 synthetic offline note",a.text.getText().toString());
        } finally {a.getPreferences(0).edit().remove("cached_text").commit();a.finish();}
    }
    @Test public void receivedImageShowsMetadata() throws Exception {
        Instrumentation inst=InstrumentationRegistry.getInstrumentation(); MainActivity a=launch();
        ContentValues values=new ContentValues(); values.put(MediaStore.Images.Media.DISPLAY_NAME,"b07-synthetic-test.png"); values.put(MediaStore.Images.Media.MIME_TYPE,"image/png");
        Uri uri=a.getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI,values); assertNotNull(uri);
        try {
            try(var output=a.getContentResolver().openOutputStream(uri)){Bitmap image=Bitmap.createBitmap(20,20,Bitmap.Config.ARGB_8888);image.compress(Bitmap.CompressFormat.PNG,100,output);}
            Intent incoming=new Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM,uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            inst.runOnMainSync(()->a.onNewIntent(incoming));inst.waitForIdleSync();
            assertTrue(a.fileInfo.getText().toString().contains("b07-synthetic-test.png"));
            assertTrue(a.status.getText().toString().contains("Received shared file"));
        } finally {a.getContentResolver().delete(uri,null,null);a.finish();}
    }
    @Test public void localNotificationIsPosted() {
        Instrumentation inst=InstrumentationRegistry.getInstrumentation();MainActivity a=launch();
        try {NotificationManager manager=a.getSystemService(NotificationManager.class);assertTrue("Notification permission required on test emulator",manager.areNotificationsEnabled());inst.runOnMainSync(()->button(a.getWindow().getDecorView(),"Show local test notification").performClick());assertTrue("Unexpected status: "+a.status.getText(),a.status.getText().toString().contains("Local notification posted"));for(int i=0;i<30&&manager.getActiveNotifications().length==0;i++)Thread.sleep(100);assertTrue("Notification missing from active list",manager.getActiveNotifications().length>0);manager.cancel(1);} catch(Exception e){throw new AssertionError(e);} finally {a.finish();}
    }
    @Test public void syntheticOcrFiveImages() throws Exception {
        String[] samples={"Hello research paper", "Document assistant", "Xin chào Việt Nam", "Học tập và tài liệu", "Scientific evidence"};
        int exact=0; var recognizer=TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
        try {
            for(int i=0;i<samples.length;i++){
                Bitmap bitmap=Bitmap.createBitmap(1600,240,Bitmap.Config.ARGB_8888);Canvas canvas=new Canvas(bitmap);canvas.drawColor(Color.WHITE);Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);paint.setColor(Color.BLACK);paint.setTextSize(78);canvas.drawText(samples[i],50,140,paint);
                String actual=Tasks.await(recognizer.process(InputImage.fromBitmap(bitmap,0)),30,TimeUnit.SECONDS).getText().trim();
                boolean match=samples[i].equals(actual);if(match)exact++;
                Log.i(TAG,"OCR sample="+(i+1)+" expected="+samples[i]+" actual="+actual+" exact="+match);
                assertFalse("OCR produced empty text for sample "+(i+1),actual.isEmpty());
            }
            Log.i(TAG,"OCR exact="+exact+"/5; generated clean text; not representative quality benchmark");
        } finally {recognizer.close();}
    }
    @Test public void syntheticQr() throws Exception {
        String value="b07demo://document/public/123";var bits=new MultiFormatWriter().encode(value,BarcodeFormat.QR_CODE,400,400);Bitmap bitmap=Bitmap.createBitmap(400,400,Bitmap.Config.ARGB_8888);
        for(int y=0;y<400;y++)for(int x=0;x<400;x++)bitmap.setPixel(x,y,bits.get(x,y)?Color.BLACK:Color.WHITE);
        var scanner=BarcodeScanning.getClient();try {var codes=Tasks.await(scanner.process(InputImage.fromBitmap(bitmap,0)),30,TimeUnit.SECONDS);assertFalse(codes.isEmpty());assertEquals(value,codes.get(0).getRawValue());Log.i(TAG,"QR synthetic payload matched");} finally {scanner.close();}
    }
}
