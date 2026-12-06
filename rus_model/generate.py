import argparse
import torch
from rus_model.model import RUSModel, encode, decode

def main():
    parser = argparse.ArgumentParser(description='Generate text with a trained RUS model.')
    parser.add_argument('--checkpoint', default='checkpoints/rus-small.pt')
    parser.add_argument('--prompt', default='Hello, I am RUS.')
    parser.add_argument('--tokens', type=int, default=200)
    parser.add_argument('--temperature', type=float, default=0.8)
    args = parser.parse_args()
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    model = RUSModel(**checkpoint['config']).to(device)
    model.load_state_dict(checkpoint['model'])
    model.eval()
    prompt = torch.tensor([encode(args.prompt)], dtype=torch.long, device=device)
    result = model.generate(prompt, args.tokens, args.temperature)[0]
    print(decode(result))

if __name__ == '__main__':
    main()
