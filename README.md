# Van Helsing

A first-person browser game about a team of cryptid hunters in a rusty old van, trying to get one photo of a monster that isn't blurry. Funny, a bit creepy, not horror.

You start in the little town of Pine Hollow. Take the van out into the foggy woods, set up trail cams, and photograph Gary (tall, mossy, antlers), Kevin the moth (huge, loves lights), the Lake Thing and the peepers. Stay warm: it's cold out there and cozy in the van.

## Play

**[Play it here](https://almostorbital.github.io/van-helsing/)**, or open `van.html` in a browser (it loads Three.js from a CDN, so you need to be online). The older Night 1 prototype is `night1.html`.

### Play with friends

On the title screen, one player types a name and clicks **Host a game**. They get a room code like `GARY42`. Friends type that code and click **Join**, then everyone walks to the van. The host's game runs the monsters; whoever sits in the driver seat drives for everyone.

Browsers connect to each other directly (WebRTC through the free [PeerJS](https://peerjs.com) service). Some strict school or office networks block that. If the host closes their tab, the game ends for everyone.

## Controls

**On a phone or tablet:** turn it sideways. The left thumb stick walks (or drives), drag on the right side to look, tap a gear slot to hold it, and the big **E** button uses whatever you're looking at. The other buttons change with what you're doing (Brake and Horn while driving, Zoom and Night vision on the roof cam...).

**On a computer:**

| On foot | |
|---|---|
| WASD + mouse | walk and look (Shift runs) |
| E | use what you're looking at: doors, seats, fridge, TV, ladder... |
| 1-4 / wheel | flashlight, camera, cryptometer, trail cams |
| Click / R | use the gear (right-click or Q lifts the camera to your eye) |
| I / Tab | the bag: your photos, bestiary and goals |
| F | van lights |

| Driving | |
|---|---|
| W / S | gas, brake and reverse |
| A / D | steer |
| Space | handbrake |
| L / H | headlights, horn |

## How it's made

- `van.html` is the whole game (Three.js).
- `models/` holds the 3D models the game loads, exported from Blender:
  - `truck.js`: the van, from `blender/make_truck.py`
  - `creatures.js`: monsters, trees, town, landmarks, van furniture, from `blender/make_creatures.py`
  - `items.js`: the flashlight, camera (the Nikon), cryptometer, tires, roof cam and desk phone, from `blender/use_items.py`
- The `blender/` scripts build the `.blend` files and export them. Run them with Blender 4.4:

```
blender --background --python blender/make_creatures.py
blender --background --python blender/use_creatures.py
```

## Credits

- Van TVs and monitors: ["CRT TV"](https://www.blendswap.com/blends/view/92822) by hecc on Blend Swap, CC BY. Its textures are from Poliigon. Converted by `blender/make_crt_tv.py`.
- Held camera: "Nikon D7100 SLR Camera + Nikkor 50mm 1.8D Lens" by swmo on Blend Swap (#77959), CC0.
- Desk phone in the van: "Phone" on Blend Swap (#79476), CC0.
