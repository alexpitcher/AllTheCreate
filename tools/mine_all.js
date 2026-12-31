// Finds blocks that give nothing when mined, which no log reports. A simulated survival player mines every modded
// block with five tools. Copy this file to kubejs/server_scripts/ of a disposable test server (the
// pack has KubeJS), start it, and read the DROP and NODROP lines in the log. It takes about 25 seconds and ends
// with NODROP_DONE. research/MOD_FIXES.md says which blocks are meant to give nothing.
let ticks = 0
ServerEvents.tick(event => {
  ticks++
  if (ticks != 100) return
  const R = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
  const FPF = Java.loadClass('net.neoforged.neoforge.common.util.FakePlayerFactory')
  const BlockPos = Java.loadClass('net.minecraft.core.BlockPos')
  const AABB = Java.loadClass('net.minecraft.world.phys.AABB')
  const IE = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
  const GT = Java.loadClass('net.minecraft.world.level.GameType')
  const Hand = Java.loadClass('net.minecraft.world.InteractionHand')
  const Blocks = Java.loadClass('net.minecraft.world.level.block.Blocks')
  const level = event.server.overworld()
  const fp = FPF.getMinecraft(level)
  fp.setGameMode(GT.SURVIVAL)
  const pos = new BlockPos(8, 200, 8)
  fp.setPos(8.5, 201, 10.5)
  const box = new AABB(0, 190, 0, 16, 210, 16)
  const silk = '[enchantments={levels:{"minecraft:silk_touch":1}}]'
  const tools = ['netherite_pickaxe', 'netherite_pickaxe' + silk, 'netherite_shovel', 'netherite_axe', 'shears']
  let n = 0, done = 0
  R.BLOCK.forEach(b => {
    const id = String(R.BLOCK.getKey(b)); if (id.startsWith('minecraft:')) return
    done++
    let out = []
    for (let t of tools) {
      let got = []
      try {
        level.setBlock(pos, Blocks.AIR.defaultBlockState(), 18)
        level.getEntitiesOfClass(IE, box).forEach(e => e.discard())
        level.setBlock(pos, b.defaultBlockState(), 18)
        fp.setItemInHand(Hand.MAIN_HAND, Item.of('minecraft:' + t))
        fp.gameMode.destroyBlock(pos)
        level.getEntitiesOfClass(IE, box).forEach(e => got.push(e.getItem().getCount() + 'x' + e.getItem().getId()))
      } catch (e) { got.push('ERR ' + String(e).substring(0, 120)) }
      out.push(got.join(','))
      if (t.indexOf('silk') > 0 && out.some(x => x && x.indexOf('ERR') < 0)) break
    }
    if (!out.some(x => x && x.indexOf('ERR') < 0)) { n++; console.info('NODROP ' + id + ' ' + out.join('|').substring(0, 200)) }
    else console.info('DROP ' + id + ' ' + out.join('|').substring(0, 150))
  })
  console.info('NODROP_DONE ' + n + ' of ' + done)
})
