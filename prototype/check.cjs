// Run from the repository root with Playwright and Chromium or BSI_BROWSER installed.
const {chromium}=require('playwright'),fs=require('fs');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.BSI_BROWSER,headless:true})
try{
fs.mkdirSync('.work',{recursive:true});const page=await browser.newPage()
page.on('pageerror',err=>{console.error(err);process.exitCode=1})
await page.clock.install({time:new Date('2026-12-19T21:16:00')})
await page.clock.pauseAt(new Date('2026-12-19T21:16:02'))
await page.goto(require('url').pathToFileURL(process.cwd()+'/prototype/bsi.html').href)
let tick=n=>page.clock.runFor(n),key=k=>page.keyboard.press(k)
async function shot(name){
console.log(name,await page.locator('canvas').getAttribute('aria-label'))
await page.locator('canvas').screenshot({path:'.work/'+name+'.png',timeout:2500})}
await shot('home')
if(process.env.BSI_PREVIEW){
 const frames=[]
 async function capture(count){
  for(let i=0;i<count;i++){
   frames.push(await page.locator('canvas').evaluate(el=>el.toDataURL().split(',')[1]))
   await tick(40)
  }
 }
 await capture(25);await key('Space');await capture(33)
 await page.locator('select').first().selectOption({index:1});await capture(72)
 for(let i=0;i<3;i++){await key('ArrowRight');await capture(32)}
 for(let i=0;i<4;i++){await key('ArrowLeft');await capture(8)}
 fs.writeFileSync('.work/preview.json',JSON.stringify(frames))
 await page.reload()
}
await key('Space');await tick(108);await shot('slide');await tick(160);await shot('player')
await page.locator('select').first().selectOption({index:1});await tick(210);await shot('dance')
await key('ArrowRight');await key('ArrowRight');await key('ArrowRight');await tick(300);await shot('settings')
const assert=require("node:assert/strict")
const state=()=>page.locator("canvas").getAttribute("aria-label")
const snap=()=>page.locator("canvas").evaluate(el=>el.toDataURL())
assert.match(await state(),/Настройки/)
await key("ArrowRight");assert.match(await state(),/Настройки/)
await key("Space");assert.equal(await page.locator("select").last().evaluate(s=>s.selectedIndex),2)
for(let i=0;i<5;i++)await key("ArrowLeft")
assert.match(await state(),/Главная/)
await key("ArrowRight");await key("Space");await tick(60)
let a=await snap();await tick(500);assert.equal(a===await snap(),true)
await key("Space");await tick(310);assert.notEqual(a===await snap(),true)
await key("Space");await tick(40);a=await snap();await key("ArrowUp");assert.notEqual(a===await snap(),true)
const rect=await page.locator('canvas').boundingBox()
const seek=f=>page.mouse.click(rect.x+(35+277*f)*rect.width/320,rect.y+147*rect.height/170)
await seek(.25);a=await snap();await seek(.75);assert.notEqual(a,await snap())
await seek(.25);assert.equal(a,await snap())
await page.locator("select").first().selectOption({index:2})
await tick(100);a=await snap();await tick(2000);assert.notEqual(a===await snap(),true)
await page.locator("select").first().selectOption({index:3})
await key("ArrowLeft");await key("Space");assert.match(await state(),/Медиатека/)
await page.setViewportSize({width:320,height:600})
assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),320)
console.log("Checks passed")
}finally{await browser.close()}
})()

