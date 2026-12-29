"""Export the existing individual star and puff sprites for the desktop renderer."""
import process_assets as p
if __name__=='__main__':
    folder=p.ASSETS/'rig'
    folder.mkdir(exist_ok=True)
    for i,sprite in enumerate(p.smug_effects((640,480))):
        sprite.save(folder/f'smug{i}.png')
