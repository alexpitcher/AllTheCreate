package uk.alexpitcher.atccompat;

import com.google.gson.*;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RenderFrameEvent;
import net.minecraft.client.CameraType;
import net.neoforged.neoforge.common.NeoForge;

import java.nio.file.*;
import java.util.*;

import static uk.alexpitcher.atccompat.PhaseBProbe.*;

 /** Disposable client-side evidence probe; never merge into shipped pack. */
public final class PhaseBClientProbe {
    private static JsonObject cases;
    private static String pendingFile;
    private static Runnable pendingDone;
    private static int pendingFrames;
    private static boolean ready, started, itemsDone, announced, bakedDone;
    private static int earlyPage;
    private static final List<List<String>> itemSheets = new ArrayList<>();
    private static final List<String> retryItems = new ArrayList<>();

    public static void clientRegister() {
        if (!active()) return;
        NeoForge.EVENT_BUS.addListener(PhaseBClientProbe::clientTick);
        NeoForge.EVENT_BUS.addListener(PhaseBClientProbe::frameDone);
    }

    private static int clientPage=0, settle=0, coinWait=0;
    
    private static void clientTick(ClientTickEvent.Post event) {
        var mc = Minecraft.getInstance();
        if(mc.getOverlay()!=null || (mc.player==null && mc.screen==null))return;
        try {
            if (cases == null) {
                if (!Files.exists(FIXTURE.resolve("cases.json"))) return;
                cases=readCases();
                var selected=new LinkedHashSet<String>();
                for(String item: List.of("ammo_box","collimator_sight","drum_magazine","extended_magazine","frame_item","holographic_sight","light_grip","light_stock","steel_ball","tactical_stock","weighted_stock","shotshell","silencer","t45_body","t45_helmet","grenade_old"))selected.add("ntgl:"+item);
                for(var page:cases.getAsJsonArray("item_pages"))
                    for(var row:page.getAsJsonObject().getAsJsonArray("items"))selected.add(row.getAsString());
                var valid=new ArrayList<String>();
                for(String id:selected) {
                    if(BuiltInRegistries.ITEM.containsKey(ResourceLocation.parse(id)))valid.add(id);
                    else log("ITEM MODEL-ONLY OR UNREGISTERED "+id);
                }
                for(int i=0;i<valid.size();i+=12)itemSheets.add(new ArrayList<>(valid.subList(i,Math.min(i+12,valid.size()))));
                log("INVENTORY registered="+valid.size()+" candidates="+selected.size()+" sheets="+itemSheets.size());
            }
            if(mc.player==null || mc.level==null)return;
            if (!ready) {
                if(!Files.exists(OUT.resolve("begin"))) return;
                mc.setScreen(null);
                mc.options.setCameraType(CameraType.FIRST_PERSON);
                ready=true;
                flag("client-ready");
                log("CLIENT READY");
            }
            if (!started) { started=true; log("PROBE STARTED"); }
            if(!bakedDone){bakedDone=true; auditBaked(mc); auditItemDefinitions(mc);}
            if(pendingFile==null && !itemsDone) {
                if(earlyPage<itemSheets.size()) {
                    int page=earlyPage;
                    mc.options.hideGui=false;
                    mc.getToasts().clear();
                    mc.setScreen(new Items(itemSheets.get(page)));
                    queueScreenshot("inventory-world-"+page,()->{earlyPage++;mc.setScreen(null);});
                } else {itemsDone=true;mc.setScreen(null);mc.options.hideGui=true;}
            } else if(pendingFile==null && itemsDone && Files.exists(OUT.resolve("coins.ready")) && !Files.exists(OUT.resolve("coins.captured"))) {
                if(++coinWait>=8) {
                    mc.options.setCameraType(CameraType.FIRST_PERSON);
                    mc.options.hideGui=true;
                    queueScreenshot("coins-use",()->{try{flag("coins.captured");}catch(Exception e){log("COIN CAPTURE ERROR "+e);}coinWait=0;});
                }
            } else if(pendingFile==null && itemsDone && Files.exists(OUT.resolve("coins.break")) && !Files.exists(OUT.resolve("coins.break.captured"))) {
                String[] pos=Files.readString(OUT.resolve("coins.pos")).split(" ");
                var p=new net.minecraft.core.BlockPos(Integer.parseInt(pos[0]),Integer.parseInt(pos[1]),Integer.parseInt(pos[2]));
                if(mc.level.getBlockState(p).isAir() || ++coinWait>=20) {
                    log("COIN CLIENT BREAK state="+mc.level.getBlockState(p));
                    queueScreenshot("coins-break",()->{try{flag("coins.break.captured");}catch(Exception e){log("COIN BREAK CAPTURE ERROR "+e);}coinWait=0;});
                }
            } else if (pendingFile == null && itemsDone && Files.exists(OUT.resolve("page-"+clientPage+".ready")) && !Files.exists(OUT.resolve("page-"+clientPage+".captured"))) {
                settle++;
                boolean synchronizedPage=pageSynchronized(mc,clientPage);
                if ((synchronizedPage && settle>=3) || settle>=30) {
                    mc.options.hideGui=true;
                    mc.options.setCameraType(CameraType.FIRST_PERSON);
                    int index=clientPage;
                    verifyPage(mc,index);
                    log("PAGE SYNC "+index+" "+synchronizedPage);
                    queueScreenshot("blocks-"+index,()->{
                        try {flag("page-"+index+".captured");}catch(Exception e){log("CAPTURE FLAG ERROR "+e);}
                        clientPage++; settle=0;
                    });
                }
            }
            if(itemsDone && pendingFile==null && Files.exists(OUT.resolve("extra.ready")) && !Files.exists(OUT.resolve("extra.captured"))) {
                queueScreenshot("connected-assembly",()->{
                    queueScreenshot("connected-assembly-next",()->{try{flag("extra.captured");}catch(Exception e){log("EXTRA CAPTURE ERROR "+e);}});
                });
            }
            if(itemsDone && Files.exists(OUT.resolve("blocks-done")) && pendingFile==null && !announced) { announced=true; flag("complete"); log("PROBE COMPLETE"); }
        } catch(Exception e) { log("CLIENT PROBE ERROR "+e); }
    }

    private static boolean pageSynchronized(Minecraft mc,int index) throws Exception {
        var rows=JsonParser.parseString(Files.readString(OUT.resolve("page-"+index+".states"))).getAsJsonArray();
        String[] coordinates=Files.readString(OUT.resolve("stage.txt")).split(" ");
        int x=Integer.parseInt(coordinates[0]),y=Integer.parseInt(coordinates[1]),z=Integer.parseInt(coordinates[2]);
        for(int i=0;i<rows.size();i++) {
            var pos=new net.minecraft.core.BlockPos(x+(i%4)*4,y,z+(i/4)*4);
            if(!mc.level.getBlockState(pos).toString().equals(rows.get(i).getAsString()))return false;
        }
        return true;
    }
    private static void verifyPage(Minecraft mc,int index) throws Exception {
        String[] coordinates=Files.readString(OUT.resolve("stage.txt")).split(" ");
        int x=Integer.parseInt(coordinates[0]),y=Integer.parseInt(coordinates[1]),z=Integer.parseInt(coordinates[2]);
        var rows=cases.getAsJsonArray("block_pages").get(index).getAsJsonObject().getAsJsonArray("cases");
        for(int i=0;i<rows.size();i++){
            var row=rows.get(i).getAsJsonArray();
            var actual=mc.level.getBlockState(new net.minecraft.core.BlockPos(x+(i%4)*4,y,z+(i/4)*4));
            var expected=row.get(0).getAsString();
            String actualId=BuiltInRegistries.BLOCK.getKey(actual.getBlock()).toString();
            var values=new HashMap<String,String>();
            String canonical=actual.toString();
            int bracket=canonical.indexOf('[');
            if(bracket>=0)for(String kv:canonical.substring(bracket+1,canonical.length()-1).split(",")){
                String[] pair=kv.split("=",2); if(pair.length==2)values.put(pair[0],pair[1]);
            }
            boolean match=expected.equals(actualId);
            for(String kv:row.get(1).getAsString().split(",")){
                if(kv.isEmpty())continue;
                var pair=kv.split("=",2);
                if(!pair[1].equals(values.get(pair[0])))match=false;
            }
            log("STATE page="+index+" slot="+i+" expected="+row+" actual="+actual+" match="+match);
        }
    }

    private static void queueScreenshot(String file,Runnable done) {
        pendingFile=file;pendingDone=done;pendingFrames=0;
    }
    private static void frameDone(RenderFrameEvent.Post event) {
        if(pendingFile==null || ++pendingFrames<3)return;
        var mc=Minecraft.getInstance();
        String file=pendingFile;
        Runnable done=pendingDone;
        pendingFile=null;pendingDone=null;
        // RenderFrameEvent.Post is after the current framebuffer was rendered.
        Screenshot.grab(OUT.toFile(),file+".png",mc.getMainRenderTarget(),result->log("SCREENSHOT "+file+" "+result.getString()));
        done.run();
    }

    // Resolve every representative registered state with the actual client model
    // manager, including the particle sprite. No world placement is inferred here.
    private static void auditBaked(Minecraft mc) {
        int ok=0, missing=0, absent=0, unmatched=0, errors=0;
        var seen=new HashSet<String>();
        for(var page:cases.getAsJsonArray("block_pages"))for(var entry:page.getAsJsonObject().getAsJsonArray("cases")){
            var row=entry.getAsJsonArray();
            String id=row.get(0).getAsString(), props=row.get(1).getAsString();
            if(!seen.add(id+"["+props+"]"))continue;
            var key=ResourceLocation.parse(id);
            if(!BuiltInRegistries.BLOCK.containsKey(key)){absent++;log("BAKED UNREGISTERED "+row);continue;}
            var block=BuiltInRegistries.BLOCK.get(key);
            var wanted=props.isEmpty()?new String[0]:props.split(",");
            var matches=block.getStateDefinition().getPossibleStates().stream().filter(state->{
                var text=state.toString();
                var bracket=text.indexOf('[');
                var actual=bracket<0?List.<String>of():Arrays.asList(text.substring(bracket+1,text.length()-1).split(","));
                return Arrays.stream(wanted).allMatch(actual::contains);
            }).toList();
            if(matches.isEmpty()){unmatched++;log("BAKED INVALID STATE "+row);continue;}
            if(!id.contains("industrial_cogwheel")){
                var dry=matches.stream().filter(v->!v.toString().contains("brinelogged=true")&&!v.toString().contains("waterlogged=true")).findFirst().orElse(matches.getFirst());
                matches=List.of(dry);
            }
            for(var state:matches) {
            try{
                var visualState=id.contains("industrial_cogwheel")?GearsRemaps.state(state):state;
                if(visualState!=state)log("REMAP "+state+" -> "+visualState+" legacyMissing="+(mc.getBlockRenderer().getBlockModel(state)==mc.getModelManager().getMissingModel()));
                var model=mc.getBlockRenderer().getBlockModel(visualState);
                var sprites=new TreeSet<String>();
                sprites.add(model.getParticleIcon().contents().name().toString());
                int quads=0;
                for(int d=-1;d<6;d++){
                    var face=d<0?null:net.minecraft.core.Direction.values()[d];
                    var q=model.getQuads(visualState,face,net.minecraft.util.RandomSource.create(0));
                    quads+=q.size();
                    for(var quad:q)sprites.add(quad.getSprite().contents().name().toString());
                }
                boolean bad=model==mc.getModelManager().getMissingModel()||sprites.contains("minecraft:missingno");
                if(bad)missing++;else ok++;
                log("BAKED "+row+" actual="+state+" quads="+quads+" missing="+bad+" sprites="+sprites);
            }catch(Throwable e){errors++;log("BAKED ERROR "+row+" "+e);}
            }
        }
        log("BAKED COMPLETE ok="+ok+" missing="+missing+" unregistered="+absent+" invalid="+unmatched+" errors="+errors);
    }

    private static void auditItemDefinitions(Minecraft mc) {
        for(String id:List.of("create_the_air_wars:anti_aircraft_launcher","create_sa:chains","createsprings:hitbox_hat","ntgl:silencer")){
            var key=ResourceLocation.parse(id);
            try{
                var stack=new ItemStack(BuiltInRegistries.ITEM.get(key));
                var model=mc.getItemRenderer().getModel(stack,mc.level,mc.player,0);
                log("ITEM MODEL "+id+" custom="+model.isCustomRenderer()+" particle="+model.getParticleIcon().contents().name()+" class="+stack.getItem().getClass().getName());
                var resource=mc.getResourceManager().getResource(ResourceLocation.fromNamespaceAndPath(key.getNamespace(),"models/item/"+key.getPath()+".json"));
                if(resource.isPresent())try(var reader=resource.get().openAsReader()){
                    var obj=JsonParser.parseReader(reader).getAsJsonObject();
                    log("ITEM DEFINITION "+id+" parent="+obj.get("parent")+" loader="+obj.get("loader")+" textures="+obj.get("textures"));
                }
            }catch(Throwable e){log("ITEM DEFINITION ERROR "+id+" "+e);}
        }
    }

    // Paint a sheet into the actual Minecraft GUI framebuffer without replacing
    // the title/connection screen, so a slow handshake cannot suppress the evidence.
    private static void drawSheet(Minecraft mc, List<String> items, GuiGraphics g, int w, int h, boolean retry) {
        g.fill(0,0,w,h,0xff262a30);
        g.drawString(mc.font,"ATC Phase B inventory • "+("in-world sheet "+earlyPage),8,6,0xffffffff);
        int columns=4, cellWidth=Math.max(30,w/columns),cellHeight=Math.max(42,(h-44)/3);
        for(int i=0;i<items.size();i++){
            String id=items.get(i);
            int x=(i%columns)*cellWidth+5,y=44+(i/columns)*cellHeight;
            g.pose().pushPose();
            g.pose().translate(x+5,y+2,0);
            g.pose().scale(2f,2f,1f);
            try{
                var stack=new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse(id)));
                g.renderItem(stack,0,0);
                log("ITEM RENDER "+id+" world="+(mc.level!=null)+" ok=true");
            }catch(Throwable e){
                log("ITEM RENDER ERROR "+id+" world="+(mc.level!=null)+" "+e);
                if(!retry)retryItems.add(id);
            }finally{g.pose().popPose();}
            String shortId=id.substring(id.indexOf(':')+1);
            g.drawString(mc.font,shortId.length()>25?shortId.substring(0,25):shortId,x,y+36,0xffffffff);
        }
        g.flush();
    }

    private static final class Items extends Screen {
        private final List<String> items;
        private final Set<String> failed=new HashSet<>();
        Items(List<String> items){super(Component.literal("ATC Phase B: item models"));this.items=items;}
        private boolean rendered;
        @Override public void render(GuiGraphics graphics,int mouseX,int mouseY,float partial) {
            if(!rendered){drawSheet(Minecraft.getInstance(),items,graphics,width,height,true);rendered=true;}
            else drawSheet(Minecraft.getInstance(),items,graphics,width,height,true);
        }
        @Override public boolean isPauseScreen(){return false;}
    }
}
