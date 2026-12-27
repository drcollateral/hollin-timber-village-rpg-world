"""Pictures of Fivefoot, made on your own graphics card with Z-Image-Turbo (free, Apache licence).

    pip install torch --index-url https://download.pytorch.org/whl/cu128
    pip install diffusers transformers accelerate
    python make_prints.py            four of each picture, saved in the folder prints
    python make_prints.py hatch 8    eight of one: hatch, line or conk
"""
import sys
from pathlib import Path

HATCH="""A Japanese shin-hanga colour woodblock print, thin dark ink outlines, flat muted colours with soft bokashi gradients, washi paper grain, cream paper border. Bird's-eye view looking straight down through a big square hatch in the plank floor of a tree house. The dark wooden planks frame the picture on all four sides. A person kneels at the near edge of the hatch, seen from above, only their arms, indigo sleeves and both hands showing, gripping a rope that drops straight down through the middle. Through the hatch, forty feet below, the jungle floor is completely covered by a pale cream fungus: a flat, matt, solid crust with tight ripples and ridged brackets like the underside of a mushroom, growing hard against the ground and the tree trunks. It is not cloud and not snow. A narrow path of laid logs crosses it. On the logs stands one tiny child seen from directly above, in a red patterned jacket and a straw hat, the end of the rope tied round the waist. Huge dark brown tree trunks plunge down on both sides, getting narrower toward the ground, and each is wrapped in the pale fungus only at its foot. Thin blue mist, green ferns in baskets hanging under the hatch. Quiet, dizzying depth."""
LINE="""A Japanese shin-hanga colour woodblock print, thin dark ink outlines, flat muted colours with soft bokashi gradients, washi paper grain, cream paper border. Deep inside an ancient jungle of gigantic tree trunks standing like columns. Every trunk is smooth pale cream white from the ground up to one sharp perfectly level line, and dark purple-brown bark above the line. The line is at the same height on every tree, all the way into the misty distance. The ground is entirely covered with the same pale cream fungus as a flat matt crust with tight ripples and ridged brackets, solid, not cloud and not snow. Crossing it on a path of narrow logs, small against the trees, a line of five villagers in indigo and rust patterned bark-cloth coats walk away, with cloths tied over their mouths, in high wooden clogs, carrying on their shoulders a long plank covered with flowers. A thin rope rises from each one's waist straight up out of the picture. High at the very top edge, the undersides of wooden walkways and small lit huts. Deep teal shade, a pale gold haze between the trunks."""
CONK="""An old folk drawing scratched with a thorn into the flat pale underside of a large shelf fungus, photographed from directly above on dark wood. The fungus is a wide half-moon shaped slab with a thick rough brown bark-like rim. Its creamy white surface has the whole drawing in warm dark brown scratched lines, fine hatching, dots and bruised sepia shading, no other colours. The naive tribal drawing shows a village of small huts high in giant trees joined by rope bridges, people lowering baskets on long ropes, and below them, filling the whole bottom of the slab, one huge sleeping animal with a round back, long hair made of many flowing threads, and many small hands reaching up the tree trunks, all stopping at one level line. Ants on the trunks. Bold primitive composition, handmade, uneven lines."""

PICTURES = {"hatch": (HATCH, 1024, 1536), "line": (LINE, 1024, 1536), "conk": (CONK, 1536, 1024)}


def main():
    names = [a for a in sys.argv[1:] if a in PICTURES] or list(PICTURES)
    many = next((int(a) for a in sys.argv[1:] if a.isdigit()), 4)
    import torch
    from diffusers import ZImagePipeline
    if not torch.cuda.is_available():
        sys.exit("No graphics card found by PyTorch. Install the CUDA version with the first command at the top of this file.")
    pipe = ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()  # keeps only the part in use on the card
    out = Path(__file__).resolve().parent / "prints"
    out.mkdir(exist_ok=True)
    for name in names:
        prompt, w, h = PICTURES[name]
        for _ in range(many):
            seed = int(torch.randint(0, 2**31, (1,)))
            f = out / f"{name}_{seed}.png"
            pipe(prompt=prompt, width=w, height=h, num_inference_steps=9, guidance_scale=0.0,
                 generator=torch.Generator("cuda").manual_seed(seed)).images[0].save(f)
            print(f)


if __name__ == "__main__":
    main()
