package uk.alexpitcher.atccompat;

import com.google.gson.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.event.CommandEvent;
import net.neoforged.neoforge.common.NeoForge;

import java.io.RandomAccessFile;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.List;

/** Disposable server-side fixture; never merge into shipped pack. */
public final class PhaseBProbe {
    static final Path OUT = Path.of("/results/logs/phase-b");
    static final Path FIXTURE = Path.of("/join/phase-b-fixture");
    static JsonObject cases;
    private static int blockPage, sx, sy, sz, waitTicks;
    private static boolean stageBuilt, stopAllowed, waitingSnapshot;
    private static int coinPhase, extraPhase;
    private static net.minecraft.core.BlockPos coinBreak;
    private static long deadline;

    public static boolean active() {
        if (!"/results/summary.md".equals(System.getenv("GITHUB_STEP_SUMMARY"))
                || !Files.isRegularFile(Path.of("/work/research/phase-b/fixture.py"))) return false;
        try(var jars=Files.list(Path.of("/join/client/mods"))){
            return jars.filter(p->p.toString().endsWith(".jar")).count()>250;
        }catch(Exception e){return false;}
    }

    public static void serverRegister() {
        if (!active()) return;
        CompletableFuture.runAsync(() -> {
            try {
                Files.createDirectories(OUT);
                var p = new ProcessBuilder("python3", "/work/research/phase-b/fixture.py", "--repo", "/work",
                        "--mods", "/join/client/mods", "--output", FIXTURE.toString())
                        .redirectErrorStream(true).redirectOutput(OUT.resolve("generator.log").toFile()).start();
                if (p.waitFor() != 0) log("GENERATOR FAILED");
                else { Files.copy(FIXTURE.resolve("cases.json"), OUT.resolve("cases.json"), StandardCopyOption.REPLACE_EXISTING); log("GENERATOR READY"); }
            } catch (Exception e) { log("GENERATOR EXCEPTION " + e); }
        });
        NeoForge.EVENT_BUS.addListener(PhaseBProbe::serverTick);
        NeoForge.EVENT_BUS.addListener(PhaseBProbe::deferStop);
    }

    static void log(String s) {
        System.out.println("ATC_PHASE_B " + s);
        try { Files.writeString(OUT.resolve("phase-b.log"), s + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND); }
        catch (Exception ignored) {}
    }

    static JsonObject readCases() throws Exception {
        return JsonParser.parseString(Files.readString(FIXTURE.resolve("cases.json"))).getAsJsonObject();
    }

    static void flag(String file) throws Exception { Files.writeString(OUT.resolve(file), "ok\n"); }

    private static void command(net.minecraft.server.MinecraftServer server, String text) {
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(), text);
    }

    // Existing join.py sends stop only after its normal checks, and waits up to
    // 180 seconds for the server to exit. Keep the disposable test alive for a
    // bounded 90-second evidence pass, then honor the original shutdown.
    private static void deferStop(CommandEvent event) {
        if (stopAllowed || deadline != 0 || !event.getParseResults().getReader().getString().equals("stop")) return;
        event.setCanceled(true);
        deadline = System.nanoTime() + 90_000_000_000L;
        try { flag("begin"); log("NORMAL CI CHECKS DONE; PHASE B WINDOW STARTED"); }
        catch(Exception e) { log("BEGIN ERROR "+e); }
    }

    private static void serverTick(ServerTickEvent.Post event) {
        if(deadline!=0 && !stopAllowed && (System.nanoTime()>=deadline || Files.exists(OUT.resolve("complete")))) {
            stopAllowed=true;
            log("EVIDENCE WINDOW ENDED complete="+Files.exists(OUT.resolve("complete")));
            command(event.getServer(),"stop");
            return;
        }
        if (deadline==0 || !Files.exists(OUT.resolve("client-ready")) || !Files.exists(FIXTURE.resolve("cases.json"))) return;
        try {
            var server = event.getServer();
            var players = server.getPlayerList().getPlayers();
            if (players.size() != 1) return;
            var player = players.getFirst();
            if (cases == null) cases = readCases();
            var pages = cases.getAsJsonArray("block_pages");
            if (!stageBuilt) {
                stageBuilt = true;
                sx = player.blockPosition().getX() + 24;
                sz = player.blockPosition().getZ() + 24;
                sy = Math.min(220, Math.max(100, player.blockPosition().getY() + 16));
                command(server, "gamemode creative @p");
                player.getAbilities().flying = true;
                player.onUpdateAbilities();
                command(server, "tp @p " + (sx+6) + " " + (sy+10) + " " + (sz-5) + " 0 55");
                command(server, "fill "+(sx-2)+" "+(sy-1)+" "+(sz-2)+" "+(sx+15)+" "+(sy-1)+" "+(sz+15)+" minecraft:smooth_stone");
                command(server, "time set noon");
                command(server, "weather clear");
                waitTicks = 10;
                Files.writeString(OUT.resolve("stage.txt"),sx+" "+sy+" "+sz);
                log("STAGE "+sx+" "+sy+" "+sz+" pages="+pages.size());
            }
            if (waitTicks>0) { waitTicks--; return; }
            if(coinPhase==0) {
                coinPhase=1;
                var level=player.serverLevel();
                var coins=BuiltInRegistries.ITEM.keySet().stream().filter(id->id.getNamespace().equals("create_currency_shops")
                        && id.getPath().endsWith("_coin")
                        && !id.getPath().contains("pile")&&!id.getPath().contains("safe")&&!id.getPath().contains("drafter")).sorted().toList();
                log("COIN ITEM IDS "+coins);
                int count=0;
                for(var id:coins) {
                    if(count>=6)break;
                    var pos=new net.minecraft.core.BlockPos(sx+(count%3)*4+2,sy,sz+(count/3)*4+2);
                    var stack=new ItemStack(BuiltInRegistries.ITEM.get(id),new int[]{1,9,16,32,9,16}[count]);
                    player.setYRot(new float[]{0,90,180,270,0,90}[count]);
                    player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,stack);
                    var base=pos.below();
                    var hit=new net.minecraft.world.phys.BlockHitResult(net.minecraft.world.phys.Vec3.atCenterOf(base).add(0,0.5,0),net.minecraft.core.Direction.UP,base,false);
                    player.setShiftKeyDown(true);
                    var result=player.gameMode.useItemOn(player,level,stack,net.minecraft.world.InteractionHand.MAIN_HAND,hit);
                    player.setShiftKeyDown(false);
                    if(level.getBlockState(pos).isAir())result=player.gameMode.useItemOn(player,level,stack,net.minecraft.world.InteractionHand.MAIN_HAND,hit);
                    var state=level.getBlockState(pos);
                    log("COIN PLACE "+id+" pos="+pos+" result="+result+" state="+state+" blockEntity="+(level.getBlockEntity(pos)==null?"null":level.getBlockEntity(pos).saveWithoutMetadata(level.registryAccess())));
                    if(state.toString().contains("create_currency_shops:coin_pile")) {
                        if(coinBreak==null)coinBreak=pos;
                        var pileHit=new net.minecraft.world.phys.BlockHitResult(net.minecraft.world.phys.Vec3.atCenterOf(pos).add(0,0.1,0),net.minecraft.core.Direction.UP,pos,false);
                        player.gameMode.useItemOn(player,level,stack,net.minecraft.world.InteractionHand.MAIN_HAND,pileHit);
                        log("COIN ADD "+id+" state="+level.getBlockState(pos)+" blockEntity="+(level.getBlockEntity(pos)==null?"null":level.getBlockEntity(pos).saveWithoutMetadata(level.registryAccess())));
                        if(coins.size()>1){
                            var other=new ItemStack(BuiltInRegistries.ITEM.get(coins.get((count+1)%coins.size())),16);
                            player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,other);
                            var mixed=player.gameMode.useItemOn(player,level,other,net.minecraft.world.InteractionHand.MAIN_HAND,pileHit);
                            log("COIN MIX "+id+" with="+coins.get((count+1)%coins.size())+" result="+mixed+" state="+level.getBlockState(pos)+" blockEntity="+(level.getBlockEntity(pos)==null?"null":level.getBlockEntity(pos).saveWithoutMetadata(level.registryAccess())));
                        }
                    }
                    count++;
                }
                if(coinBreak==null){
                    // Still exercise the actual break path on a valid forced
                    // state, and explicitly distinguish it from real placement.
                    coinBreak=new net.minecraft.core.BlockPos(sx+2,sy,sz+2);
                    command(server,"setblock "+coinBreak.getX()+" "+coinBreak.getY()+" "+coinBreak.getZ()+" create_currency_shops:coin_pile[coin_type=copper,coins=16,facing=north]");
                    log("COIN FORCED FALLBACK "+player.serverLevel().getBlockState(coinBreak));
                }
                player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,ItemStack.EMPTY);
                command(server, "tp @p "+(sx+6)+" "+(sy+10)+" "+(sz-5)+" 0 55");
                Files.writeString(OUT.resolve("coins.pos"),coinBreak.getX()+" "+coinBreak.getY()+" "+coinBreak.getZ());
                flag("coins.ready");
                return;
            }
            if(coinPhase==1){
                if(!Files.exists(OUT.resolve("coins.captured")))return;
                coinPhase=2;
                var state=player.serverLevel().getBlockState(coinBreak);
                boolean broke=player.gameMode.destroyBlock(coinBreak);
                log("COIN ACTUAL BREAK before="+state+" result="+broke+" after="+player.serverLevel().getBlockState(coinBreak));
                flag("coins.break");
                return;
            }
            if(coinPhase==2){
                if(!Files.exists(OUT.resolve("coins.break.captured")))return;
                coinPhase=3;
            }
            if(waitingSnapshot) {
                var page=pages.get(blockPage).getAsJsonObject().getAsJsonArray("cases");
                var actual=new JsonArray();
                for(int j=0;j<page.size();j++)actual.add(player.serverLevel().getBlockState(new net.minecraft.core.BlockPos(sx+(j%4)*4,sy,sz+(j/4)*4)).toString());
                Files.writeString(OUT.resolve("page-"+blockPage+".states"),actual.toString());
                flag("page-"+blockPage+".ready");
                waitingSnapshot=false;return;
            }
            if (blockPage == pages.size()) {
                if(extraPhase==0){
                    extraPhase=1;
                    extraStage(server,player);
                    waitTicks=20;
                    return;
                }
                if(extraPhase==1){
                    extraPhase=2;
                    var level=player.serverLevel();
                    for(var pos:List.of(new net.minecraft.core.BlockPos(sx+11,sy,sz+2),new net.minecraft.core.BlockPos(sx+12,sy,sz+2))) {
                        var be=level.getBlockEntity(pos);
                        if(be!=null)try{log("KINETIC "+pos+" "+be.getClass().getName()+" speed="+be.getClass().getMethod("getSpeed").invoke(be));}catch(Exception e){log("KINETIC ERROR "+e);}
                    }
                    flag("extra.ready");
                    return;
                }
                if (!Files.exists(OUT.resolve("extra.captured")))return;
                if (!Files.exists(OUT.resolve("blocks-done"))) { flag("blocks-done"); log("BLOCK PAGES COMPLETE "+blockPage); }
                return;
            }
            if (Files.exists(OUT.resolve("page-"+blockPage+".ready")) && !Files.exists(OUT.resolve("page-"+blockPage+".captured"))) return;
            if (Files.exists(OUT.resolve("page-"+blockPage+".captured"))) { blockPage++; return; }
            command(server, "fill "+(sx-2)+" "+sy+" "+(sz-2)+" "+(sx+15)+" "+(sy+4)+" "+(sz+15)+" minecraft:air");
            command(server, "tp @p "+(sx+6)+" "+(sy+13)+" "+(sz-8)+" 0 55");
            var page = pages.get(blockPage).getAsJsonObject().getAsJsonArray("cases");
            for(int j=0;j<page.size();j++){
                var row=page.get(j).getAsJsonArray();
                var id=row.get(0).getAsString();
                var state=row.get(1).getAsString();
                if(!BuiltInRegistries.BLOCK.containsKey(ResourceLocation.parse(id))) {
                    log("UNREGISTERED BLOCK "+id+" "+state);
                    continue;
                }
                command(server,"setblock "+(sx+(j%4)*4)+" "+sy+" "+(sz+(j/4)*4)+" "+id+(state.isEmpty()?"":"["+state+"]"));
            }
            log("PLACED page="+blockPage+" "+page);
            waitingSnapshot=true;waitTicks=3;
        } catch (Exception e) { log("SERVER PROBE ERROR "+e); }
    }

    private static void extraStage(net.minecraft.server.MinecraftServer server,net.minecraft.server.level.ServerPlayer player) {
        command(server,"fill "+(sx-2)+" "+sy+" "+(sz-2)+" "+(sx+15)+" "+(sy+4)+" "+(sz+15)+" minecraft:air");
        command(server,"time set noon");
        var level=player.serverLevel();
        var blocks=BuiltInRegistries.BLOCK.keySet().stream().filter(id->id.getNamespace().equals("simulatedcoasters")).sorted().toList();
        var items=BuiltInRegistries.ITEM.keySet().stream().filter(id->id.getNamespace().equals("simulatedcoasters")).sorted().toList();
        log("COASTER BLOCKS "+blocks+" ITEMS "+items);
        var anchor=blocks.stream().filter(id->id.getPath().contains("anchor")).findFirst();
        var track=items.stream().filter(id->id.getPath().equals("coaster_track")).findFirst();
        if(track.isEmpty())track=items.stream().filter(id->id.getPath().contains("track")&&!id.getPath().contains("incomplete")&&!id.getPath().contains("anchor")&&!id.getPath().contains("material")).findFirst();
        if(anchor.isPresent()&&track.isPresent()) {
            var points=List.of(new net.minecraft.core.BlockPos(sx+1,sy+1,sz+1),new net.minecraft.core.BlockPos(sx+1,sy+1,sz+7),new net.minecraft.core.BlockPos(sx+7,sy+2,sz+10));
            for(var point:points) {
                command(server,"setblock "+point.getX()+" "+point.getY()+" "+point.getZ()+" "+anchor.get());
                log("COASTER ANCHOR "+point+" "+level.getBlockState(point));
            }
            for(int i=0;i<2;i++){
                player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,new ItemStack(BuiltInRegistries.ITEM.get(track.get()),64));
                for(var point:List.of(points.get(i),points.get(i+1))){
                    var stack=player.getMainHandItem();
                    var hit=new net.minecraft.world.phys.BlockHitResult(net.minecraft.world.phys.Vec3.atCenterOf(point).add(0,.5,0),net.minecraft.core.Direction.UP,point,false);
                    var result=player.gameMode.useItemOn(player,level,stack,net.minecraft.world.InteractionHand.MAIN_HAND,hit);
                    log("COASTER USE "+track.get()+" "+point+" result="+result+" stack="+player.getMainHandItem());
                }
            }
            for(var point:points){
                var be=level.getBlockEntity(point);
                log("COASTER DATA "+point+" "+(be==null?"null":be.saveWithoutMetadata(level.registryAccess())));
            }
        }
        command(server,"setblock "+(sx+10)+" "+sy+" "+(sz+2)+" create:creative_motor[facing=east]");
        command(server,"setblock "+(sx+11)+" "+sy+" "+(sz+2)+" dndecor:industrial_cogwheel[axis=x]");
        command(server,"setblock "+(sx+12)+" "+sy+" "+(sz+2)+" dndecor:large_industrial_cogwheel[axis=x]");
        // A representative contiguous assembled rail and breech, in addition
        // to the separately placed orientations already captured.
        command(server,"setblock "+(sx+10)+" "+sy+" "+(sz+8)+" cbc_at:cast_iron_rocket_pod_breech[facing=east]");
        command(server,"setblock "+(sx+11)+" "+sy+" "+(sz+8)+" cbc_at:cast_iron_rocket_pod_rail[assembled=true,facing=east]");
        command(server,"setblock "+(sx+12)+" "+sy+" "+(sz+8)+" cbc_at:cast_iron_rocket_pod_rail[assembled=true,facing=east]");
        player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,ItemStack.EMPTY);
        command(server,"tp @p "+(sx+6)+" "+(sy+9)+" "+(sz-4)+" 0 55");
    }

}
