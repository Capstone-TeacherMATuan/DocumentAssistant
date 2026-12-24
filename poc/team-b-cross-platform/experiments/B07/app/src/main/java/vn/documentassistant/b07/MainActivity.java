package vn.documentassistant.b07;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.speech.tts.TextToSpeech;
import android.view.*;
import android.widget.*;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import com.google.mlkit.vision.barcode.BarcodeScanning;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int CAMERA=10, PICK=11, NOTIFY=12;
    TextView status, fileInfo;
    EditText text;
    private ImageView preview;
    private Bitmap photo;
    private Uri file;
    private TextToSpeech tts;
    private boolean ttsReady=false;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout content=new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL); content.setPadding(28,24,28,40);
        ScrollView scroll=new ScrollView(this); scroll.addView(content); setContentView(scroll);
        TextView heading=new TextView(this); heading.setText("B07 · Mobile capabilities PoC"); heading.setTextSize(24); content.addView(heading);
        TextView subtitle=new TextView(this); subtitle.setText("Android test harness · Use synthetic documents. Camera returns a preview-sized image. Links and permissions are simulated."); content.addView(subtitle);
        status=new TextView(this); status.setTextIsSelectable(true); content.addView(status);
        button(content,"Capture camera image",()->capture());
        preview=new ImageView(this); preview.setAdjustViewBounds(true); content.addView(preview,new LinearLayout.LayoutParams(-1,320));
        button(content,"OCR selected or captured image",()->ocr());
        button(content,"Scan QR from selected or captured image",()->scanQr());
        text=new EditText(this); text.setHint("Extracted or sample text"); text.setMinLines(3); content.addView(text);
        button(content,"Save text offline",()->{getPreferences(MODE_PRIVATE).edit().putString("cached_text",text.getText().toString()).apply();log("Text saved locally; no network request.");});
        button(content,"Load saved text",()->{text.setText(getPreferences(MODE_PRIVATE).getString("cached_text",""));log("Loaded locally saved text.");});
        button(content,"Read text aloud",()->speak());
        button(content,"Choose PDF or image",()->pick());
        fileInfo=new TextView(this); fileInfo.setText("No file selected"); content.addView(fileInfo);
        button(content,"Share selected file",()->share());
        button(content,"Show local test notification",()->notifyLocal());
        button(content,"Run three link checks",()->testLinks());
        tts=new TextToSpeech(this, code->{ttsReady=code==TextToSpeech.SUCCESS;if(ttsReady)tts.setLanguage(Locale.forLanguageTag("vi-VN"));});
        if(state!=null){String uri=state.getString("file");if(uri!=null)file=Uri.parse(uri); text.setText(state.getString("text", ""));if(file!=null)describe(file);}
        log("Ready. Test on a device; results are not iOS or remote-push evidence.");
        handleIntent(getIntent());
    }
    private void button(LinearLayout l,String label,Runnable action){Button b=new Button(this);b.setText(label);b.setOnClickListener(v->action.run());l.addView(b);}
    private void log(String s){status.setText(s);}
    private void capture(){try{Intent i=new Intent(MediaStore.ACTION_IMAGE_CAPTURE);startActivityForResult(i,CAMERA);}catch(ActivityNotFoundException e){log("No camera app available. Try a physical device or emulator with camera configured.");}}
    private void pick(){Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/pdf","image/*"});try{startActivityForResult(i,PICK);}catch(ActivityNotFoundException e){log("No document picker available.");}}
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(result!=RESULT_OK||data==null){log("Action cancelled or returned no data.");return;}if(request==CAMERA){Object v=data.getExtras()==null?null:data.getExtras().get("data");if(v instanceof Bitmap){photo=(Bitmap)v;file=null;fileInfo.setText("No file selected");preview.setImageBitmap(photo);log("Camera thumbnail captured; image is not full resolution.");}else log("Camera returned no thumbnail.");}else if(request==PICK&&data.getData()!=null){file=data.getData();try{getContentResolver().takePersistableUriPermission(file,Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(SecurityException ignored){}describe(file);}}
    private InputImage image(){try{if(file!=null&&String.valueOf(getContentResolver().getType(file)).startsWith("image/"))return InputImage.fromFilePath(this,file);if(photo!=null)return InputImage.fromBitmap(photo,0);log("Capture an image or choose an image file first.");}catch(Exception e){log("Cannot open image: "+e.getMessage());}return null;}
    private void ocr(){InputImage input=image();if(input==null)return;var recognizer=TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);recognizer.process(input).addOnSuccessListener(r->{text.setText(r.getText());log("OCR completed. Review text manually; no accuracy claim.");}).addOnFailureListener(e->log("OCR failed: "+e.getMessage())).addOnCompleteListener(t->recognizer.close());}
    private void scanQr(){InputImage input=image();if(input==null)return;var scanner=BarcodeScanning.getClient();scanner.process(input).addOnSuccessListener(results->{if(results.isEmpty()){log("No barcode detected; preview resolution may be too low.");return;}String raw=results.get(0).getRawValue();log("Barcode content (not opened): "+String.valueOf(raw));}).addOnFailureListener(e->log("QR scan failed: "+e.getMessage())).addOnCompleteListener(t->scanner.close());}
    private void describe(Uri uri){String name="unknown";try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){if(c!=null&&c.moveToFirst())name=c.getString(0);}catch(Exception e){log("Cannot read file metadata: "+e.getMessage());}fileInfo.setText("Selected: "+name+"\nURI: "+uri);}
    private void share(){if(file==null){log("Choose or receive a file first.");return;}try{Intent i=new Intent(Intent.ACTION_SEND);String type=getContentResolver().getType(file);i.setType(type==null?"application/octet-stream":type);i.putExtra(Intent.EXTRA_STREAM,file);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);startActivity(Intent.createChooser(i,"Share file"));}catch(Exception e){log("Share failed: "+e.getMessage());}}
    private void speak(){if(!ttsReady){log("TTS engine not ready or unavailable.");return;}int language=tts.setLanguage(Locale.forLanguageTag("vi-VN"));if(language==TextToSpeech.LANG_MISSING_DATA||language==TextToSpeech.LANG_NOT_SUPPORTED){log("Vietnamese voice unavailable on this device.");return;}tts.speak(text.getText().toString(),TextToSpeech.QUEUE_FLUSH,null,"b07");log("TTS requested; verify audio and pronunciation on device.");}
    private void notifyLocal(){if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},NOTIFY);return;}NotificationManager n=getSystemService(NotificationManager.class);n.createNotificationChannel(new NotificationChannel("demo","B07 local test",NotificationManager.IMPORTANCE_DEFAULT));Intent i=new Intent(Intent.ACTION_VIEW,Uri.parse("b07demo://document/public/123"),this,MainActivity.class);PendingIntent p=PendingIntent.getActivity(this,0,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);Notification note=new Notification.Builder(this,"demo").setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("B07 local notification").setContentText("Tap to open a public test link").setContentIntent(p).setAutoCancel(true).build();n.notify(1,note);log("Local notification posted; this is not remote push.");}
    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){super.onRequestPermissionsResult(request,permissions,results);if(request==NOTIFY)log(results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED?"Notification permission granted; tap the button again.":"Notification permission denied.");}
    String linkDecision(Uri uri){if(uri==null||!"b07demo".equals(uri.getScheme())||!"document".equals(uri.getHost()))return "Invalid link";var parts=uri.getPathSegments();if(parts.size()!=2||parts.get(1).isEmpty())return "Invalid link";if("private".equals(parts.get(0)))return "Denied: private document requires server authorization (simulated)";if("public".equals(parts.get(0)))return "Public demo document: "+parts.get(1);return "Invalid link";}
    private void testLinks(){log(linkDecision(Uri.parse("b07demo://document/public/123"))+"\n"+linkDecision(Uri.parse("b07demo://document/private/123"))+"\n"+linkDecision(Uri.parse("b07demo://document/unknown/123")));}
    private void handleIntent(Intent i){if(i==null)return;if(Intent.ACTION_SEND.equals(i.getAction())){Uri u=Build.VERSION.SDK_INT>=33?i.getParcelableExtra(Intent.EXTRA_STREAM,Uri.class):i.getParcelableExtra(Intent.EXTRA_STREAM);if(u!=null){file=u;describe(u);log("Received shared file; read access may be temporary.");}}else if(Intent.ACTION_VIEW.equals(i.getAction())){log(linkDecision(i.getData()));}}
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);handleIntent(intent);}
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);if(file!=null)out.putString("file",file.toString());out.putString("text",text.getText().toString());}
    @Override public void onDestroy(){if(tts!=null){tts.stop();tts.shutdown();}super.onDestroy();}
}
