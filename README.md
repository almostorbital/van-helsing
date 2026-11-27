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
  - `truck.js`: the van, from `blender/make_chevy_shell.py` (the body and back doors) and `blender/make_truck.py` (everything inside)
  - `creatures.js`: monsters, trees, town, landmarks, van furniture, from `blender/make_creatures.py`
  - `items.js`: the hand-made flashlight, camera and cryptometer, from `blender/use_items.py`
- The `blender/` scripts build the `.blend` files and export them. Run them with Blender 4.4:

```
blender --background --python blender/make_creatures.py
blender --background --python blender/use_creatures.py
```

## Credits

The van body is based on ["2003 Chevrolet Express GMC Savana 2500 Cargo Van"](https://sketchfab.com/3d-models/2003-chevrolet-express-gmc-savana-2500-cargo-van-ed2a0b37a01e4e51ba5b82c35d4a9dae) by [Ddiaz Design](https://sketchfab.com/ddiaz-design), licensed under [CC BY 4.0](http://creativecommons.org/licenses/by/4.0/). It was rescaled, its back doors were cut out to open, and its badges, plate, seats and wheels were removed.
