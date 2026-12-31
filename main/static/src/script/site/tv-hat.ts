// What comes by chance on Poures TV, the works of art and the random segments, out of a hat
// (tv-programme.ts). A TV may be on for a whole night, and chance alone would bring the same
// question twice in an hour. So the hat knows what this screen has had, by its name: nothing comes
// again before all the others have been on, and the kind that hasn't been on for longest is next.
export type Lot = {name: string; kind: string};

export class Hat<One> {
  private readonly read: (one: One) => Lot;
  private readonly names: string[] = []; // that have been on, the last one at the end
  private readonly kinds: string[] = [];

  constructor(read: (one: One) => Lot) {
    this.read = read;
  }

  /** It is on, whoever has picked it. */
  see(one: One): void {
    const {name, kind} = this.read(one);
    for (const [list, it] of [
      [this.names, name],
      [this.kinds, kind],
    ] as const) {
      if (list.includes(it)) list.splice(list.indexOf(it), 1);
      list.push(it);
    }
  }

  has(one: One): boolean {
    return this.names.includes(this.read(one).name);
  }

  /** One of these. When they have all been on, one of the half from longest ago. */
  draw(from: One[]): One | null {
    const fresh = from.filter((one) => !this.has(one));
    const left = fresh.length ? fresh : this.oldest(from);
    const turn = (one: One): number => this.kinds.indexOf(this.read(one).kind);
    const first = Math.min(...left.map(turn));
    const found = left.filter((one) => turn(one) === first);
    return found[Math.floor(Math.random() * found.length)] ?? null;
  }

  private oldest(from: One[]): One[] {
    const turn = (one: One): number => this.names.indexOf(this.read(one).name);
    return [...from]
      .sort((one, other) => turn(one) - turn(other))
      .slice(0, Math.ceil(from.length / 2));
  }
}
