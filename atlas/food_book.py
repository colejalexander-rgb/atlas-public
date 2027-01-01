"""What the Food app knows before the owner types anything (FOOD-01): common foods and a first set of recipes.

The days and calories are rough, general figures, and the page calls them so. The recipes were written for Atlas.
"""
# id | name | where it is kept | days it keeps, empty for long | counted in g, ml or each | a usual package | kcal for 100 g or ml, or for one | words on a receipt
FOODS = """
milk|Milk|fridge|9|ml|3785|50|milk, 2% milk, whole milk, skim milk
eggs|Eggs|fridge|30|each|12|72|egg, eggs, large eggs
butter|Butter|fridge|90|g|454|717|butter, unsalted butter, salted butter
cheddar|Cheddar or other block cheese|fridge|40|g|227|403|cheddar, cheddar cheese, colby, colby jack, cheese block, monterey jack
shredded-cheese|Shredded cheese|fridge|30|g|227|390|shredded cheese, shredded cheddar, shredded mozzarella, shredded mexican, mexican cheese, mozzarella
parmesan|Parmesan|fridge|120|g|227|420|parmesan, parmesan cheese, grated parmesan
cream-cheese|Cream cheese|fridge|40|g|227|342|cream cheese
yogurt|Plain yogurt|fridge|20|g|907|75|yogurt, greek yogurt, plain yogurt
sour-cream|Sour cream|fridge|21|g|454|190|sour cream
chicken-breast|Chicken breast|fridge|2|g|900|120|chicken breast, chicken breasts, boneless chicken
chicken-thighs|Chicken thighs|fridge|2|g|900|180|chicken thigh, chicken thighs, chicken drumstick, chicken leg
ground-beef|Ground beef|fridge|2|g|454|250|ground beef, ground chuck, beef ground, ground round
ground-turkey|Ground turkey|fridge|2|g|454|170|ground turkey
pork-chops|Pork chops|fridge|3|g|700|200|pork chop, pork chops, pork loin
bacon|Bacon|fridge|10|g|340|420|bacon
sausage|Smoked sausage|fridge|14|g|370|300|smoked sausage, kielbasa, polska kielbasa
raw-sausage|Raw sausage|fridge|2|g|454|300|sausage, sausages, italian sausage, pork sausage, breakfast sausage, bratwurst, brats, chorizo
hot-dogs|Hot dogs|fridge|14|each|8|150|hot dog, hot dogs, franks, wieners
deli-meat|Deli meat|fridge|5|g|227|110|deli meat, sliced turkey, lunch meat, deli ham, sliced ham, deli turkey
tofu|Tofu|fridge|20|g|397|90|tofu
tortillas|Tortillas|fridge|25|each|10|145|tortilla, tortillas, flour tortillas
carrots|Carrots|fridge|28|g|907|41|carrot, carrots, baby carrots
celery|Celery|fridge|14|g|454|15|celery
broccoli|Broccoli|fridge|6|g|450|34|broccoli, broccoli crown
spinach|Spinach or salad greens|fridge|6|g|227|22|spinach, baby spinach, spring mix, salad mix, lettuce, romaine
cabbage|Cabbage|fridge|35|g|900|25|cabbage, coleslaw mix, cole slaw
bell-pepper|Bell peppers|fridge|10|each|3|30|bell pepper, bell peppers, green pepper, red pepper, pepper bell
mushrooms|Mushrooms|fridge|6|g|227|22|mushroom, mushrooms
cucumber|Cucumber|fridge|7|each|1|45|cucumber, cucumbers
green-onions|Green onions|fridge|8|each|6|5|green onion, green onions, scallions
apples|Apples|fridge|30|each|8|95|apple, apples, gala apples, honeycrisp, fuji apples
bananas|Bananas|counter|5|each|6|105|banana, bananas
oranges|Oranges|fridge|21|each|8|65|orange, oranges, mandarins, clementines
lemon|Lemons or limes|fridge|21|each|2|20|lemon, lemons, lime, limes
berries|Berries|fridge|4|g|454|45|strawberries, blueberries, raspberries, berries
grapes|Grapes|fridge|8|g|900|69|grapes
tomatoes|Tomatoes|counter|6|each|4|22|tomato, tomatoes, roma tomatoes
potatoes|Potatoes|counter|28|g|2268|77|potato, potatoes, russet potatoes, red potatoes, gold potatoes
sweet-potatoes|Sweet potatoes|counter|25|g|900|86|sweet potato, sweet potatoes, yams
onions|Onions|counter|35|each|6|45|onion, onions, yellow onion, yellow onions
garlic|Garlic|counter|60|each|10|5|garlic
avocado|Avocados|counter|4|each|2|240|avocado, avocados
bread|Bread|counter|7|each|20|75|bread, wheat bread, white bread, sandwich bread
buns|Buns or rolls|counter|6|each|8|130|buns, hamburger buns, hot dog buns, rolls, dinner rolls
bagels|Bagels|counter|6|each|6|270|bagel, bagels
frozen-vegetables|Frozen mixed vegetables|freezer||g|340|65|frozen vegetables, mixed vegetables, stir fry vegetables, steamable vegetables
frozen-peas|Frozen peas|freezer||g|340|77|frozen peas, peas frozen
frozen-broccoli|Frozen broccoli|freezer||g|340|30|frozen broccoli, broccoli florets frozen
frozen-corn|Frozen corn|freezer||g|340|85|frozen corn, corn frozen
frozen-berries|Frozen fruit|freezer||g|1360|50|frozen fruit, frozen berries, frozen strawberries, frozen blueberries
frozen-fries|Frozen fries or tots|freezer||g|794|150|french fries, fries, tater tots, hash browns
frozen-pizza|Frozen pizza|freezer||each|1|1400|frozen pizza, pizza
fish-fillets|Frozen fish fillets|freezer||g|680|85|frozen fish, frozen fish fillets, frozen tilapia, frozen cod, frozen salmon, fish sticks
fresh-fish|Fresh fish|fridge|2|g|454|130|fish, fish fillets, salmon, cod, tilapia, haddock, catfish, trout
meatballs|Frozen meatballs|freezer||g|737|270|meatball, meatballs
dumplings|Frozen dumplings|freezer||g|600|200|dumplings, potstickers, gyoza
ice-cream|Ice cream|freezer||ml|1420|115|ice cream
rice|Rice|pantry||g|907|360|rice, white rice, long grain rice, jasmine rice, brown rice
pasta|Pasta|pantry||g|454|370|pasta, spaghetti, penne, rotini, macaroni, elbow macaroni, noodles, linguine
mac-and-cheese|Boxed mac and cheese|pantry||each|1|1000|mac and cheese, mac cheese, macaroni and cheese, macaroni cheese
ramen|Ramen noodles|pantry||each|1|380|ramen, ramen noodles, instant noodles
oats|Oats|pantry||g|1190|380|oats, rolled oats, old fashioned oats, quick oats, oatmeal
cereal|Cereal|pantry|120|g|340|380|cereal, corn flakes, cheerios
flour|Flour|pantry||g|2268|364|flour, all purpose flour
pancake-mix|Pancake mix|pantry||g|907|350|pancake mix
sugar|Sugar|pantry||g|1814|387|sugar, granulated sugar, brown sugar
peanut-butter|Peanut butter|pantry||g|454|600|peanut butter
jelly|Jelly or jam|pantry||g|510|255|jelly, jam, preserves, grape jelly
honey|Honey or syrup|pantry||g|340|300|honey, syrup, maple syrup, pancake syrup
canned-tuna|Canned tuna|pantry||each|1|100|tuna, canned tuna, chunk light tuna
canned-chicken|Canned chicken|pantry||each|1|250|canned chicken
black-beans|Black beans, canned|pantry||each|1|350|black beans
kidney-beans|Kidney or chili beans, canned|pantry||each|1|350|kidney beans, chili beans, pinto beans
chickpeas|Chickpeas, canned|pantry||each|1|350|chickpeas, garbanzo, garbanzo beans
refried-beans|Refried beans, canned|pantry||each|1|350|refried beans
baked-beans|Baked beans, canned|pantry||each|1|500|baked beans
lentils|Lentils, dry|pantry||g|454|350|lentils
diced-tomatoes|Diced tomatoes, canned|pantry||each|1|90|diced tomatoes, canned tomatoes, crushed tomatoes, rotel
tomato-sauce|Tomato or pasta sauce|pantry||each|1|250|tomato sauce, pasta sauce, marinara, spaghetti sauce
canned-corn|Corn, canned|pantry||each|1|200|canned corn, sweet corn, whole kernel corn
canned-soup|Canned soup|pantry||each|1|220|soup, chicken noodle soup, tomato soup, cream of mushroom, cream of chicken
broth|Broth or bouillon|pantry||ml|946|5|broth, chicken broth, bouillon, beef broth, stock
salsa|Salsa|pantry||g|454|30|salsa
coconut-milk|Coconut milk, canned|pantry||each|1|700|coconut milk
tortilla-chips|Tortilla chips|pantry|45|g|312|490|tortilla chips
crackers|Crackers|pantry|90|g|385|480|crackers, saltines
popcorn|Popcorn|pantry||g|907|375|popcorn
nuts|Nuts|pantry|180|g|454|600|nuts, peanuts, almonds, cashews, mixed nuts
granola-bars|Granola bars|pantry||each|12|150|granola bar, granola bars
raisins|Raisins|pantry||g|567|300|raisins
oil|Cooking oil|pantry||ml|1419|820|vegetable oil, canola oil, olive oil, cooking oil
vinegar|Vinegar|pantry||ml|946|18|vinegar
soy-sauce|Soy sauce|pantry||ml|444|55|soy sauce
hot-sauce|Hot sauce|pantry||ml|354|10|hot sauce, sriracha
bbq-sauce|Barbecue sauce|pantry||ml|532|170|bbq sauce, barbecue sauce
ketchup|Ketchup|fridge|180|ml|900|110|ketchup
mustard|Mustard|fridge|300|ml|400|60|mustard
mayo|Mayonnaise|fridge|70|ml|887|680|mayo, mayonnaise, miracle whip
ranch|Salad dressing|fridge|70|ml|473|430|ranch, salad dressing, dressing, italian dressing
curry|Curry powder or paste|pantry||g|50|325|curry powder, curry paste
chili-powder|Chili or taco seasoning|pantry||g|70|280|chili powder, taco seasoning, chili seasoning
cinnamon|Cinnamon|pantry||g|60|250|cinnamon
italian-seasoning|Italian seasoning|pantry||g|30|270|italian seasoning, oregano, basil
garlic-powder|Garlic powder|pantry||g|90|330|garlic powder
salt-pepper|Salt and pepper|pantry||g|700|0|salt, black pepper, table salt
coffee|Coffee|pantry||g|700|0|coffee, ground coffee
tea|Tea|pantry||each|100|0|tea bags, tea
juice|Juice|fridge|10|ml|1750|45|juice, orange juice, apple juice
soda|Soda or sparkling water|pantry||ml|4260|20|soda, cola, sparkling water, seltzer
"""
# About what one weighs in grams, for what is counted in a kitchen and often sold by weight.
PIECE = dict(bananas=150,apples=180,oranges=150,lemon=90,onions=170,tomatoes=120,cucumber=300,avocado=200)
PIECE["bell-pepper"] = 160
# What nearly every kitchen has, offered first when the list is filled for the first time.
FIRST = ("eggs milk butter shredded-cheese bread tortillas rice pasta mac-and-cheese ramen oats peanut-butter jelly potatoes onions garlic carrots bananas apples "
         "frozen-vegetables black-beans canned-tuna tomato-sauce diced-tomatoes canned-soup salsa chicken-breast ground-beef yogurt oil soy-sauce salt-pepper").split()

# A stand-in counted in another unit has its own amount behind a colon.
# One recipe: its first line is id | name | minutes | chopping from 0 (none) to 2 | how it is cooked | servings.
# The second is what goes in, each as: foods that fit, best first, with a slash between | how much of it, in the unit of the first | how it is said.
# An amount of 0 is a little of something that is not counted or missed. A + in front is good to have but can be left out.
# The steps follow. Stove steps use medium heat and turning the pan, because electric coils heat unevenly.
RECIPES = """
egg-fried-rice | Egg fried rice | 15 | 0 | stove | 2
rice|185|1 cup dry rice, or 3 cups cooked ; eggs|3|3 eggs ; frozen-vegetables/frozen-peas/frozen-corn|170|1 1/2 cups frozen vegetables ; soy-sauce|30|2 tablespoons soy sauce ; oil|15|1 tablespoon oil
Cook the rice first if none is left over. Cold rice fries better: put leftovers in the fridge within 2 hours and use them within 4 days.
Heat the oil in a wide pan on medium. Scramble the eggs and put them aside.
Put in the frozen vegetables for 3 minutes, then the rice. Press it flat, leave it 2 minutes, turn the pan halfway, then stir.
Stir in the soy sauce and the eggs, and go on until everything is steaming hot.

bean-quesadillas | Black bean quesadillas | 12 | 0 | stove | 2
tortillas|4|4 tortillas ; black-beans/refried-beans|1|1 can beans ; shredded-cheese/cheddar|110|1 cup cheese ; +salsa|60|salsa on the side
Drain the beans and mash them roughly with a fork.
Spread beans and cheese on half of each tortilla and fold it.
Cook on medium in a dry pan, 2 to 3 minutes a side, turning the pan once so it browns evenly.

tuna-pasta | Tuna tomato pasta | 15 | 0 | stove | 3
pasta|225|half a pound of pasta ; canned-tuna|2|2 cans tuna ; tomato-sauce/diced-tomatoes|1|1 jar or can of tomato sauce ; +parmesan/shredded-cheese|30|cheese on top
Boil the pasta until it is done and keep half a cup of the water.
Drain it, put it back in the pot with the sauce and the drained tuna, and warm it on low.
Loosen it with the water if it is dry.

peanut-noodles | Peanut noodles | 12 | 0 | stove | 2
pasta/ramen:2|200|7 ounces of noodles ; peanut-butter|64|1/4 cup peanut butter ; soy-sauce|45|3 tablespoons soy sauce ; +honey/sugar|10|a little honey or sugar ; +hot-sauce|5|hot sauce ; +frozen-vegetables/frozen-broccoli|170|a handful of frozen vegetables
Boil the noodles. Put the frozen vegetables in for the last 3 minutes.
Keep a cup of the water. Stir the peanut butter, soy sauce, honey and a few spoons of the hot water until smooth.
Drain the noodles and mix everything, with more water if it is thick.

ramen-egg | Ramen with egg and vegetables | 8 | 0 | stove | 1
ramen|1|1 pack ramen ; eggs|1|1 or 2 eggs ; +frozen-vegetables/frozen-peas/spinach|85|a handful of vegetables
Boil the water with the vegetables in it, then put in the noodles.
After 1 minute crack in the egg, turn the heat down and leave it 3 minutes. The yolk is still soft then. For a firm one leave it 6.
Use half of the seasoning if it is too salty.

mac-tuna-peas | Mac and cheese with tuna and peas | 12 | 0 | stove | 3
mac-and-cheese|1|1 box mac and cheese ; canned-tuna/canned-chicken/hot-dogs|1|1 can tuna ; frozen-peas/frozen-broccoli/frozen-vegetables|130|1 cup frozen peas ; milk|60|1/4 cup milk ; butter|28|2 tablespoons butter
Boil the macaroni and put the frozen peas in for the last 2 minutes.
Drain, then stir in the butter, milk and cheese powder.
Fold in the drained tuna.

sheet-sausage | Sausage and potato sheet pan | 45 | 1 | oven | 3
sausage|370|1 smoked sausage ; potatoes|700|4 medium potatoes ; frozen-broccoli/broccoli/carrots/bell-pepper:2|340|a bag of broccoli ; oil|30|2 tablespoons oil ; salt-pepper|0|salt and pepper
Heat the oven to 425 °F. Cut the potatoes in cubes and the sausage in coins.
Mix the potatoes with oil and salt on a sheet pan and bake 20 minutes.
Add the sausage and broccoli and bake 15 to 20 minutes more.

chicken-thigh-bake | Baked chicken thighs and potatoes | 50 | 1 | oven | 3
chicken-thighs/chicken-breast|800|6 chicken thighs ; potatoes/sweet-potatoes|700|4 medium potatoes ; oil|30|2 tablespoons oil ; garlic-powder/italian-seasoning/chili-powder|0|any seasoning ; salt-pepper|0|salt and pepper
Heat the oven to 425 °F. Cut the potatoes in chunks and put them on a sheet pan with oil and salt.
Season the chicken and lay it between the potatoes.
Bake 35 to 45 minutes, until the thickest piece reads 165 °F.

salsa-chicken-rice | Salsa chicken and rice | 35 | 0 | stove, one pot | 4
chicken-breast/chicken-thighs|600|3 chicken breasts ; rice|185|1 cup dry rice ; salsa|450|1 jar salsa ; black-beans|1|1 can black beans ; +shredded-cheese|60|cheese on top
Put the rice, salsa, drained beans and 1 1/2 cups of water in a pot. Lay the chicken on top.
Bring it to a boil, cover it and cook on low for 25 minutes without lifting the lid.
Check that the chicken reads 165 °F. Pull it apart with two forks and stir it in.

chili | Easy chili | 35 | 1 | stove, one pot | 5
ground-beef/ground-turkey|454|1 pound ground beef ; kidney-beans/black-beans|2|2 cans beans ; diced-tomatoes/tomato-sauce|2|2 cans diced tomatoes ; chili-powder|20|2 tablespoons chili seasoning ; +onions|1|1 onion
Brown the meat with the chopped onion on medium until it reads 160 °F, or 165 °F for turkey. Drain the fat.
Add everything else, with the beans drained, and half a can of water.
Simmer 20 minutes, stirring now and then. What is left freezes well.

bean-chili | Bean chili without chopping | 25 | 0 | stove, one pot | 4
kidney-beans/black-beans|1|1 can kidney beans ; black-beans/chickpeas|1|1 can black beans ; diced-tomatoes/salsa:400|1|1 can diced tomatoes ; frozen-corn/canned-corn:1|170|1 cup frozen corn ; chili-powder|15|1 1/2 tablespoons chili seasoning ; +shredded-cheese|60|cheese on top
Drain the beans. Put everything in a pot with half a cup of water.
Simmer 20 minutes on medium-low and stir now and then.

lentil-curry | Lentil coconut curry | 35 | 0 | stove, one pot | 4
lentils|225|1 cup dry lentils ; coconut-milk|1|1 can coconut milk ; diced-tomatoes/tomato-sauce|1|1 can diced tomatoes ; curry|12|2 tablespoons curry powder ; rice|185|1 cup dry rice ; salt-pepper|0|salt
Rinse the lentils. Put them in a pot with the coconut milk, tomatoes, curry and a can of water.
Simmer 25 to 30 minutes, stirring now and then, until soft. Salt at the end.
Cook the rice beside it.

chickpea-curry | Chickpea tomato curry | 20 | 0 | stove | 3
chickpeas|2|2 cans chickpeas ; diced-tomatoes/tomato-sauce|1|1 can diced tomatoes ; curry|8|4 teaspoons curry powder ; rice|185|1 cup dry rice ; +yogurt/coconut-milk:0.25|60|a spoon of yogurt ; +spinach|85|a few handfuls of spinach
Start the rice.
Simmer the drained chickpeas, tomatoes and curry for 12 minutes on medium.
Stir in the spinach for the last minute and serve with yogurt.

tacos | Ground beef tacos | 20 | 0 | stove | 3
ground-beef/ground-turkey|454|1 pound ground beef ; tortillas|6|6 tortillas ; chili-powder|28|1 packet taco seasoning ; shredded-cheese|60|1/2 cup cheese ; salsa|120|1/2 cup salsa ; +spinach/cabbage|60|greens
Brown the meat on medium until it reads 160 °F, or 165 °F for turkey. Drain the fat.
Stir in the seasoning and half a cup of water and simmer 4 minutes.
Warm the tortillas in a dry pan and fill them.

burrito-bowl | Bean and rice bowl | 20 | 0 | stove | 2
rice|185|1 cup dry rice ; black-beans/kidney-beans/refried-beans|1|1 can black beans ; salsa|120|1/2 cup salsa ; shredded-cheese/cheddar|60|1/2 cup cheese ; +frozen-corn/canned-corn:0.5|85|corn ; +sour-cream/yogurt|30|sour cream
Cook the rice.
Warm the beans and corn with a spoon of salsa.
Put it all in a bowl with the cheese on the hot rice.

baked-potato | Loaded baked potatoes | 12 | 0 | microwave | 2
potatoes|700|2 large potatoes ; shredded-cheese/cheddar|60|1/2 cup cheese ; butter/sour-cream|28|2 tablespoons butter ; +black-beans/baked-beans/broccoli:150/frozen-broccoli:150|1|beans or broccoli on top ; salt-pepper|0|salt and pepper
Wash the potatoes and prick them all over with a fork.
Microwave 8 to 10 minutes, turning them halfway, until a fork goes in easily.
Cut them open and fill them.

spanish-tortilla | Potato and egg skillet | 25 | 1 | stove | 2
potatoes/frozen-fries|400|2 medium potatoes ; eggs|4|4 eggs ; oil/butter|30|2 tablespoons oil ; +onions|1|1 onion ; +shredded-cheese|30|cheese ; salt-pepper|0|salt and pepper
Cut the potatoes small so they cook through, and the onion with them.
Fry them covered on medium for 12 to 15 minutes, stirring every few minutes.
Pour the beaten eggs over, cover, and cook on low until they are set.

scrambled-toast | Eggs on toast | 7 | 0 | stove | 1
eggs|2|2 eggs ; bread/bagels/buns|2|2 slices of bread ; butter/oil|10|a little butter ; +cheddar/shredded-cheese|20|cheese ; salt-pepper|0|salt and pepper
Toast the bread.
Melt the butter on medium-low, pour in the beaten eggs and stir slowly until just set.

breakfast-burritos | Breakfast burritos | 20 | 0 | stove | 4
eggs|6|6 eggs ; tortillas|4|4 tortillas ; shredded-cheese|85|3/4 cup cheese ; frozen-fries/potatoes|250|2 cups hash browns or tots ; +bacon/sausage|85|bacon or sausage ; +salsa|60|salsa
Cook the hash browns as the bag says, and the bacon beside them.
Scramble the eggs.
Fill the tortillas and roll them. Wrapped in foil they freeze for a month.

oatmeal | Peanut butter banana oatmeal | 5 | 0 | microwave | 1
oats|45|1/2 cup oats ; milk|240|1 cup milk or water ; peanut-butter|16|1 tablespoon peanut butter ; bananas/apples/raisins:40/frozen-berries:100|1|1 banana ; +honey/sugar|7|a little honey
Microwave the oats and milk in a deep bowl for 2 minutes and stir.
Stir in the peanut butter and top with the fruit.

overnight-oats | Overnight oats | 5 | 0 | no cooking | 1
oats|45|1/2 cup oats ; milk|120|1/2 cup milk ; yogurt|75|1/4 cup yogurt ; +berries/frozen-berries/bananas:1|75|fruit ; +honey/jelly|10|honey or jam
Stir everything in a jar and leave it in the fridge overnight.

pbj | Peanut butter and jelly sandwich | 3 | 0 | no cooking | 1
bread/bagels/tortillas|2|2 slices of bread ; peanut-butter|32|2 tablespoons peanut butter ; jelly/honey/bananas:1|20|1 tablespoon jelly
Spread and fold.

tuna-melt | Tuna melt | 10 | 0 | stove | 2
canned-tuna|2|2 cans tuna ; bread/buns/bagels|4|4 slices of bread ; cheddar/shredded-cheese|60|4 slices of cheese ; mayo|30|2 tablespoons mayonnaise ; butter/oil|14|1 tablespoon butter
Mix the drained tuna with the mayonnaise.
Fill the sandwiches with tuna and cheese and butter the outside.
Cook on medium-low, 3 to 4 minutes a side, turning the pan once.

grilled-cheese-soup | Grilled cheese and soup | 12 | 0 | stove | 1
bread|2|2 slices of bread ; cheddar/shredded-cheese|56|2 slices of cheese ; butter/mayo|14|1 tablespoon butter ; canned-soup|1|1 can soup
Warm the soup.
Butter the outside of the bread, put the cheese inside, and cook on medium-low for 3 to 4 minutes a side.

turkey-wrap | Deli wrap | 5 | 0 | no cooking | 1
tortillas/bread/bagels|1|1 tortilla ; deli-meat/canned-tuna:1/canned-chicken:0.5|85|4 slices of deli meat ; cheddar/shredded-cheese/cream-cheese|28|a slice of cheese ; +spinach/cucumber:0.25/bell-pepper:0.25|30|greens ; +mustard/mayo/ranch|10|mustard or dressing
Lay it all on the tortilla and roll it up tightly.

chickpea-salad | Chickpea salad sandwich | 8 | 0 | no cooking | 2
chickpeas|1|1 can chickpeas ; mayo/yogurt|45|3 tablespoons mayonnaise ; bread/tortillas|4|4 slices of bread ; +mustard|5|1 teaspoon mustard ; salt-pepper|0|salt and pepper
Drain the chickpeas and mash them with a fork.
Stir in the mayonnaise and mustard and fill the sandwiches.

pasta-meat-sauce | Pasta with meat sauce | 25 | 0 | stove | 4
pasta|340|3/4 pound pasta ; ground-beef/ground-turkey/raw-sausage/meatballs|454|1 pound ground beef ; tomato-sauce|1|1 jar pasta sauce ; +parmesan/shredded-cheese|30|cheese on top
Brown the meat on medium until it reads 160 °F, or 165 °F for turkey, then drain the fat.
Pour in the sauce and simmer 10 minutes while the pasta boils.
Mix and top with cheese.

garlic-spinach-pasta | Creamy spinach pasta | 15 | 0 | stove | 3
pasta|225|half a pound of pasta ; cream-cheese/sour-cream|110|half a block of cream cheese ; spinach/frozen-broccoli/frozen-peas|170|a bag of spinach ; garlic-powder/garlic|0|garlic powder ; +parmesan/shredded-cheese|30|cheese
Boil the pasta and keep a cup of the water.
Drain it, and stir in the cream cheese, garlic and half of the water on low until smooth.
Stir in the spinach by the handful until it wilts.

carbonara-ish | Bacon and egg pasta | 20 | 1 | stove | 2
pasta|200|7 ounces of pasta ; eggs|2|2 eggs ; bacon/sausage|115|5 slices of bacon ; parmesan/shredded-cheese|45|1/2 cup cheese ; salt-pepper|0|black pepper
Cut the bacon in pieces and fry it. Boil the pasta and keep a cup of the water.
Beat the eggs with the cheese.
Take the pan off the heat, mix in the hot pasta, then the eggs, stirring fast. Loosen it with hot water. The eggs stay soft, so choose another recipe for anyone who has to avoid them.

cabbage-sausage | Fried cabbage and sausage | 25 | 1 | stove | 3
cabbage|700|half a cabbage ; sausage/bacon|370|1 smoked sausage ; oil/butter|15|1 tablespoon oil ; +onions|1|1 onion ; salt-pepper|0|salt and pepper
Cut the sausage in coins, and the cabbage and onion in strips.
Brown the sausage on medium, then add the cabbage and a splash of water.
Cover for 10 minutes, then uncover and stir until the edges brown.

pepper-stir-fry | Chicken and frozen vegetable stir fry | 20 | 1 | stove | 3
chicken-breast/chicken-thighs/tofu/pork-chops|500|1 pound chicken ; frozen-vegetables/frozen-broccoli/broccoli|340|1 bag frozen vegetables ; soy-sauce|45|3 tablespoons soy sauce ; rice|185|1 cup dry rice ; +honey/sugar|15|1 tablespoon honey ; oil|15|1 tablespoon oil
Start the rice. Cut the chicken in thin strips.
Fry the chicken in the oil on medium-high for 6 to 7 minutes until the thickest piece reads 165 °F, and put it aside.
Cook the vegetables in the same pan until the water is gone.
Stir in the chicken, soy sauce and honey.

pork-chops-apples | Pan pork chops with apples | 25 | 1 | stove | 2
pork-chops|450|2 pork chops ; apples|2|2 apples ; butter/oil|28|2 tablespoons butter ; +cinnamon|0|a pinch of cinnamon ; salt-pepper|0|salt and pepper
Salt the chops. Cook them on medium for 4 to 6 minutes a side until they read 145 °F, then let them rest 3 minutes.
Slice the apples and cook them in the same pan with the butter until soft.

fish-rice | Baked fish and rice | 25 | 0 | oven | 2
fish-fillets/fresh-fish|340|2 fish fillets ; rice|185|1 cup dry rice ; butter/oil|20|a spoon of butter ; frozen-broccoli/frozen-peas/frozen-vegetables|200|frozen vegetables ; +lemon|1|lemon ; salt-pepper|0|salt and pepper
Heat the oven to 400 °F. Start the rice.
Lay the fish and vegetables on a sheet pan with butter and salt.
Bake 15 to 20 minutes, until the fish flakes and reads 145 °F.

meatball-subs | Meatball subs | 25 | 0 | oven | 3
meatballs|370|12 frozen meatballs ; tomato-sauce|1|1 jar pasta sauce ; buns/bread|3|3 rolls ; shredded-cheese/cheddar|85|3/4 cup cheese
Simmer the meatballs in the sauce, covered, for 15 to 20 minutes, until one cut open is steaming hot (165 °F).
Fill the rolls, top with cheese and put them under the broiler for a minute or two. Watch them.

dumpling-soup | Dumpling soup | 12 | 0 | stove, one pot | 2
dumplings|300|12 frozen dumplings ; broth/canned-soup:2|946|1 carton broth ; frozen-vegetables/spinach/cabbage|120|a handful of vegetables ; soy-sauce|10|a little soy sauce
Bring the broth to a boil and put in the dumplings and vegetables.
Simmer as long as the dumpling bag says and season with soy sauce.

tortilla-pizza | Tortilla pizza | 12 | 0 | oven | 1
tortillas/bagels/bread|2|2 tortillas ; tomato-sauce/salsa:60|0.25|1/4 cup sauce ; shredded-cheese|85|3/4 cup cheese ; +italian-seasoning|0|Italian seasoning ; +mushrooms/bell-pepper:0.5/sausage|50|any topping
Heat the oven to 425 °F.
Bake the bare tortillas 3 minutes so that they stay crisp, then top them.
Bake 6 to 8 minutes until the cheese bubbles.

nachos | Loaded nachos | 12 | 0 | oven | 2
tortilla-chips|170|half a bag of tortilla chips ; black-beans/refried-beans/kidney-beans|1|1 can black beans ; shredded-cheese/cheddar|115|1 cup cheese ; salsa|120|1/2 cup salsa ; +sour-cream/yogurt|30|sour cream
Heat the oven to 400 °F. Spread the chips on a sheet pan.
Top with drained beans and cheese and bake 6 to 8 minutes.
Add the salsa at the end.

pancakes | Pancakes | 15 | 0 | stove | 2
pancake-mix/flour|200|1 1/2 cups pancake mix ; milk|240|1 cup milk ; eggs|1|1 egg ; +honey|40|syrup ; +bananas/berries:100/frozen-berries:100|1|fruit
Stir the mix, milk and egg until just wet. With plain flour add 1 tablespoon of baking powder and a little salt and sugar.
Cook on medium-low, turning when bubbles stay open. Turn the pan as you go.

yogurt-bowl | Yogurt bowl | 3 | 0 | no cooking | 1
yogurt|225|1 cup yogurt ; bananas/berries:120/apples/frozen-berries:120/grapes:120|1|any fruit ; oats/cereal/nuts/granola-bars:1|30|oats, cereal or nuts ; +honey/jelly|10|honey
Put the fruit and oats on the yogurt.

apple-peanut-butter | Apple and peanut butter | 2 | 1 | no cooking | 1
apples/bananas/celery:100/carrots:100|1|1 apple ; peanut-butter/nuts|32|2 tablespoons peanut butter
Slice the apple and dip it.

stovetop-popcorn | Stovetop popcorn | 8 | 0 | stove | 2
popcorn|80|1/3 cup popcorn kernels ; oil|30|2 tablespoons oil ; salt-pepper|0|salt
Heat the oil with 3 kernels in a covered pot on medium. When they pop, add the rest.
Shake the pot often, and take it off when the pops are 2 seconds apart.

egg-salad | Egg salad sandwiches | 18 | 0 | stove | 2
eggs|4|4 eggs ; bread/bagels/tortillas|4|4 slices of bread ; mayo/yogurt|30|2 tablespoons mayonnaise ; +mustard|5|1 teaspoon mustard ; salt-pepper|0|salt and pepper
Boil the eggs 11 minutes, then cool them in cold water and peel them.
Mash them with the mayonnaise and mustard and fill the sandwiches.
"""

def foods():
    out = {}
    for line in FOODS.strip().splitlines():
        id,name,place,days,base,size,kcal,words = (p.strip() for p in line.split("|"))
        out[id] = dict(id=id,name=name,place=place,days=int(days) if days else None,base=base,size=float(size),kcal=float(kcal),words=[w.strip() for w in words.split(",")],piece=PIECE.get(id),own=False)
    return out
def recipes():
    out = {}
    for block in RECIPES.strip().split("\n\n"):
        head,parts,*steps = block.splitlines()
        id,name,minutes,chop,how,servings = (p.strip() for p in head.split("|"))
        needs = []
        for part in parts.split(" ; "):
            names,amount,said = (p.strip() for p in part.split("|"))
            fit = [n.partition(":") for n in names.lstrip("+").split("/")]
            needs.append(dict(foods=[n[0] for n in fit],amounts=[float(n[2] or amount) for n in fit],text=said,extra=names.startswith("+")))
        out[id] = dict(id=id,name=name,minutes=int(minutes),chop=int(chop),how=how,servings=int(servings),needs=needs,steps=steps,own=False)
    return out
