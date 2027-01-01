// Test only, never part of the pack: tools/single.py copies this into a disposable client's kubejs/client_scripts.
// It creates a new single-player world, flies in one direction over new terrain, and logs lines that start with ATC.
const $Minecraft = Java.loadClass('net.minecraft.client.Minecraft')
const $TitleScreen = Java.loadClass('net.minecraft.client.gui.screens.TitleScreen')
const $LevelSettings = Java.loadClass('net.minecraft.world.level.LevelSettings')
const $GameType = Java.loadClass('net.minecraft.world.level.GameType')
const $Difficulty = Java.loadClass('net.minecraft.world.Difficulty')
const $GameRules = Java.loadClass('net.minecraft.world.level.GameRules')
const $DataConfiguration = Java.loadClass('net.minecraft.world.level.WorldDataConfiguration')
const $WorldOptions = Java.loadClass('net.minecraft.world.level.levelgen.WorldOptions')
const $WorldPresets = Java.loadClass('net.minecraft.world.level.levelgen.presets.WorldPresets')
const $Long = Java.loadClass('java.lang.Long')
// Rhino refuses const and let inside a function that runs more than once, so everything is declared here.
let ticks = 0, menuAt = 0, joinedAt = 0, reportedAt = 0, created = false, flying = false
let profileAt = 0, profileStopped = false
let serverTicks = -1, serverMovedAt = 0, longest = 0, now = 0, server = null, mc = null

NativeEvents.onEvent('net.neoforged.neoforge.client.event.ClientTickEvent$Post', event => {
  mc = $Minecraft.getInstance()
  now = Date.now()
  ticks++
  if (!created) {
    if (mc.screen == null || mc.getOverlay() != null) return
    if (!(mc.screen instanceof $TitleScreen)) {
      // Welcome and warning screens of mods
      if (ticks % 60 == 0) mc.screen.onClose()
      return
    }
    if (menuAt == 0) {
      menuAt = now
      console.info('ATC MENU')
    }
    // Leaves time to measure the main menu
    if (now - menuAt < ATC_MENU_SECONDS * 1000) return
    created = true
    console.info('ATC CREATE')
    mc.createWorldOpenFlows().createFreshLevel('atc-single',
      new $LevelSettings('atc-single', $GameType.CREATIVE, false, $Difficulty.PEACEFUL, true, new $GameRules(), $DataConfiguration.DEFAULT),
      new $WorldOptions($Long.valueOf('ATC_SEED'), true, false),
      registries => $WorldPresets.createNormalWorldDimensions(registries), mc.screen)
    return
  }
  if (mc.player == null || mc.level == null) return
  if (joinedAt == 0) {
    joinedAt = now
    serverMovedAt = now
    console.info('ATC JOINED')
    console.info('ATC DISPLAY w=' + mc.getWindow().getWidth() + ' h=' + mc.getWindow().getHeight())
    if (ATC_PROFILE_SECONDS > 0) mc.player.connection.sendCommand('spark profiler cancel')
  }
  if (mc.screen != null && ticks % 100 == 0) mc.screen.onClose()
  server = mc.getSingleplayerServer()
  if (server != null) {
    // How long the world has stood still. A tick that never ends shows too, as long as the client still runs.
    if (server.getTickCount() != serverTicks || mc.isPaused()) {
      serverTicks = server.getTickCount()
      serverMovedAt = now
    }
    longest = Math.max(longest, now - serverMovedAt)
  }
  if (now - joinedAt > ATC_REST_SECONDS * 1000 && mc.screen == null) {
    if (!flying) {
      flying = true
      console.info('ATC EXPLORE')
      profileAt = now
      if (ATC_PROFILE_SECONDS > 0) mc.player.connection.sendCommand('spark profiler start --thread *')
    }
    if (ATC_PROFILE_SECONDS > 0 && !profileStopped && now - profileAt >= ATC_PROFILE_SECONDS * 1000) {
      profileStopped = true
      mc.player.connection.sendCommand('spark profiler stop --save-to-file')
    }
    mc.player.getAbilities().flying = true
    mc.player.onUpdateAbilities()
    mc.options.keyJump.setDown(mc.player.getY() < 200)
    mc.options.keyUp.setDown(mc.player.getY() >= 150)
    mc.options.keySprint.setDown(mc.player.getY() >= 150)
  }
  if (now - reportedAt > 5000) {
    reportedAt = now
    console.info('ATC STATE t=' + Math.floor((now - joinedAt) / 1000) + ' x=' + Math.floor(mc.player.getX()) + ' y=' + Math.floor(mc.player.getY()) + ' z=' + Math.floor(mc.player.getZ()) +
      ' fps=' + mc.getFps() + ' ticks=' + serverTicks + ' stall=' + longest)
    longest = 0
  }
})
