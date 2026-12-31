// The page as page_parts.py joins it, for the checks that run in Node. test_page_parts.py proves that both give the same.
const fs=require('node:fs'),path=require('node:path')
const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8').replace(/\r\n/g,'\n')
const parts=(folder,kind)=>fs.readdirSync(path.join(__dirname,'page',folder)).filter(n=>/^\d{3}-/.test(n)&&n.endsWith('.'+kind)).sort().map(n=>read(`page/${folder}/${n}`)).join('')
const libraries=JSON.parse(read('page/libraries.json')).map(read)
const put=(page,mark,text)=>{const [before,after,...more]=page.split(mark);if(after===undefined||more.length)throw Error(mark+' must be there once');return before+text+after}
const html=put(put(read('index.html'),'/*STYLE*/\n',parts('style','css')),'/*SCRIPT*/\n',libraries.map(t=>t+'\n').join('')+parts('script','js'))
// Without the first part, which sets up the browser's own look before anything else runs.
const code=html.slice(html.indexOf('let session=0'),html.lastIndexOf('</script>'))
module.exports={html,libraries,code}
if(require.main===module)process.stdout.write(html)
