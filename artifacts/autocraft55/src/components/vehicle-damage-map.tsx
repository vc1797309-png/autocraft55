import type { KeyboardEvent, MouseEvent } from 'react';
import type { AutoCraftDamageMarkInput } from '@workspace/api-client-react';

export type VehicleDamageMark = Pick<
  AutoCraftDamageMarkInput,
  'part' | 'x' | 'y' | 'severity' | 'description'
>;

type DamageZone = {
  id: string;
  part: string;
  path: string;
  centerX: number;
  centerY: number;
};

const zones: DamageZone[] = [
  { id: 'front-bumper', part: 'Передний бампер', path: 'M224 17 Q260 11 296 17 L302 31 H218 Z', centerX: 260, centerY: 24 },
  { id: 'hood', part: 'Капот', path: 'M208 38 Q260 31 312 38 L305 76 H215 Z', centerX: 260, centerY: 57 },
  { id: 'front-left-fender', part: 'Переднее левое крыло', path: 'M191 45 H205 V87 H190 Z', centerX: 197, centerY: 66 },
  { id: 'front-right-fender', part: 'Переднее правое крыло', path: 'M315 45 H329 L330 87 H315 Z', centerX: 322, centerY: 66 },
  { id: 'front-left-wheel', part: 'Переднее левое колесо', path: 'M180 54 Q174 50 168 55 L166 79 Q172 84 180 79 Z', centerX: 173, centerY: 67 },
  { id: 'front-right-wheel', part: 'Переднее правое колесо', path: 'M340 54 Q346 50 352 55 L354 79 Q348 84 340 79 Z', centerX: 347, centerY: 67 },
  { id: 'front-left-door', part: 'Передняя левая дверь', path: 'M198 88 H214 V133 H198 Z', centerX: 206, centerY: 110 },
  { id: 'front-right-door', part: 'Передняя правая дверь', path: 'M306 88 H322 V133 H306 Z', centerX: 314, centerY: 110 },
  { id: 'roof', part: 'Крыша', path: 'M216 83 Q260 79 304 83 V145 Q260 149 216 145 Z', centerX: 260, centerY: 114 },
  { id: 'rear-left-door', part: 'Задняя левая дверь', path: 'M198 137 H214 V178 H198 Z', centerX: 206, centerY: 157 },
  { id: 'rear-right-door', part: 'Задняя правая дверь', path: 'M306 137 H322 V178 H306 Z', centerX: 314, centerY: 157 },
  { id: 'rear-left-fender', part: 'Заднее левое крыло', path: 'M190 173 H205 V199 H191 Z', centerX: 197, centerY: 186 },
  { id: 'rear-right-fender', part: 'Заднее правое крыло', path: 'M315 173 H330 L329 199 H315 Z', centerX: 322, centerY: 186 },
  { id: 'rear-left-wheel', part: 'Заднее левое колесо', path: 'M180 160 Q174 156 168 161 L166 185 Q172 190 180 185 Z', centerX: 173, centerY: 173 },
  { id: 'rear-right-wheel', part: 'Заднее правое колесо', path: 'M340 160 Q346 156 352 161 L354 185 Q348 190 340 185 Z', centerX: 347, centerY: 173 },
  { id: 'rear-bumper', part: 'Задний бампер', path: 'M218 207 H302 L296 222 Q260 228 224 222 Z', centerX: 260, centerY: 216 },
];

const severityOptions: { value: VehicleDamageMark['severity']; label: string }[] = [
  { value: 'minor', label: 'Незначительное' },
  { value: 'medium', label: 'Среднее' },
  { value: 'major', label: 'Серьёзное' },
];

function severityLabel(value: string) {
  return severityOptions.find((option) => option.value === value)?.label ?? 'Не указан';
}

function markerColor(value: string) {
  if (value === 'major') return '#a83d34';
  if (value === 'medium') return '#d17b37';
  return '#bd835c';
}

type VehicleDamageMapProps = {
  savedDamage: VehicleDamageMark[];
  newDamage: VehicleDamageMark[];
  onAdd: (mark: VehicleDamageMark) => void;
  onChange: (index: number, mark: VehicleDamageMark) => void;
  onRemove: (index: number) => void;
};

export default function VehicleDamageMap({
  savedDamage,
  newDamage,
  onAdd,
  onChange,
  onRemove,
}: VehicleDamageMapProps) {
  const addMark = (part: string, x: number, y: number) => {
    onAdd({
      part,
      x: Math.max(0, Math.min(100, x)),
      y: Math.max(0, Math.min(100, y)),
      severity: 'minor',
      description: '',
    });
  };

  const handleZoneClick = (event: MouseEvent<SVGGElement>, zone: DamageZone) => {
    const svg = event.currentTarget.ownerSVGElement;
    const rect = svg?.getBoundingClientRect();
    if (!rect || rect.width === 0 || rect.height === 0) return;
    addMark(
      zone.part,
      ((event.clientX - rect.left) / rect.width) * 100,
      ((event.clientY - rect.top) / rect.height) * 100,
    );
  };

  const handleZoneKeyDown = (event: KeyboardEvent<SVGGElement>, zone: DamageZone) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    addMark(zone.part, (zone.centerX / 520) * 100, (zone.centerY / 240) * 100);
  };

  const allMarks = [
    ...savedDamage.map((mark, index) => ({ ...mark, key: `saved-${index}`, saved: true })),
    ...newDamage.map((mark, index) => ({ ...mark, key: `new-${index}`, saved: false })),
  ];

  return (
    <div>
      <p className="mb-3 text-xs leading-5 text-muted-foreground">
        Нажмите на деталь автомобиля: бампер, капот, крышу, дверь, крыло или колесо.
      </p>
      <svg
        viewBox="0 0 520 240"
        role="group"
        aria-label="Интерактивная схема осмотра автомобиля"
        className="h-auto w-full rounded-xl border border-border bg-[#f4f2ed]"
        data-testid="svg-damage-map"
      >
        <path
          d="M196 26 Q198 16 215 14 H305 Q322 16 324 26 L340 54 Q347 64 347 80 V163 Q347 178 340 190 L324 215 Q322 225 305 226 H215 Q198 225 196 215 L180 190 Q173 178 173 163 V80 Q173 64 180 54 Z"
          fill="#d9ddd9"
          stroke="#69716d"
          strokeWidth="3"
        />
        <path d="M211 42 Q260 35 309 42 L304 76 H216 Z" fill="#aab5b2" stroke="#818b87" strokeWidth="2" />
        <path d="M216 82 Q260 78 304 82 V146 Q260 150 216 146 Z" fill="#8f9c99" stroke="#717c78" strokeWidth="2" />
        <path d="M216 151 H304 L309 187 Q260 194 211 187 Z" fill="#aab5b2" stroke="#818b87" strokeWidth="2" />
        <path d="M205 79 H315 M205 150 H315" stroke="#7b8581" strokeWidth="2" />
        <text x="260" y="9" textAnchor="middle" fill="#66716c" fontSize="9" letterSpacing="1.5">ПЕРЕД АВТОМОБИЛЯ</text>
        <text x="260" y="238" textAnchor="middle" fill="#66716c" fontSize="9" letterSpacing="1.5">ЗАД АВТОМОБИЛЯ</text>

        {zones.map((zone) => {
          const marked = allMarks.some((mark) => mark.part === zone.part);
          return (
            <g
              key={zone.id}
              role="button"
              tabIndex={0}
              aria-label={`Отметить дефект: ${zone.part}`}
              aria-pressed={marked}
              onClick={(event) => handleZoneClick(event, zone)}
              onKeyDown={(event) => handleZoneKeyDown(event, zone)}
              className="cursor-pointer outline-none"
              data-testid={`damage-zone-${zone.id}`}
            >
              <title>{`Отметить дефект: ${zone.part}`}</title>
              <path
                d={zone.path}
                fill={marked ? '#d88669' : '#d09b75'}
                fillOpacity={marked ? 0.9 : 0.17}
                stroke={marked ? '#9e4737' : '#a66f4c'}
                strokeWidth={marked ? 2.5 : 1.5}
                strokeDasharray={marked ? undefined : '4 3'}
                className="transition-colors hover:!fill-[#bd835c] hover:!fill-opacity-70 focus:!fill-[#bd835c] focus:!fill-opacity-70"
              />
            </g>
          );
        })}

        {allMarks.map((mark) => {
          const cx = (mark.x / 100) * 520;
          const cy = (mark.y / 100) * 240;
          return (
            <g key={mark.key} pointerEvents="none" data-testid={`damage-marker-${mark.key}`}>
              <circle cx={cx} cy={cy} r="8" fill={markerColor(mark.severity)} stroke="#fff" strokeWidth="2.5" />
              <text x={cx + 11} y={cy + 4} fontSize="10" fontWeight="700" fill="#713d30">
                {mark.part}
              </text>
            </g>
          );
        })}
      </svg>

      <div className="mt-3 space-y-2">
        {allMarks.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border px-3 py-3 text-xs text-muted-foreground">
            Отметок пока нет. Сохранённые дефекты появятся здесь и попадут в акт приёмки.
          </p>
        ) : (
          allMarks.map((mark, index) => {
            const pendingIndex = index - savedDamage.length;
            return (
              <div
                key={mark.key}
                className="rounded-lg border border-border bg-background p-3"
                data-testid={`damage-entry-${mark.key}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-semibold">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: markerColor(mark.severity) }} />
                    {mark.part}
                    {mark.saved && <span className="text-[10px] font-normal text-muted-foreground">Сохранено</span>}
                  </div>
                  {!mark.saved && (
                    <button
                      type="button"
                      className="text-xs text-destructive underline underline-offset-2"
                      onClick={() => onRemove(pendingIndex)}
                      aria-label={`Удалить отметку: ${mark.part}`}
                      data-testid={`button-remove-damage-${pendingIndex}`}
                    >
                      Удалить
                    </button>
                  )}
                </div>
                {mark.saved ? (
                  <p className="mt-1 text-xs text-muted-foreground">
                    {severityLabel(mark.severity)}{mark.description ? ` · ${mark.description}` : ''}
                  </p>
                ) : (
                  <div className="mt-2 grid gap-2 sm:grid-cols-[180px_1fr]">
                    <select
                      className="field !min-h-9 text-xs"
                      value={mark.severity}
                      onChange={(event) => onChange(pendingIndex, { ...mark, severity: event.target.value as VehicleDamageMark['severity'] })}
                      aria-label={`Уровень дефекта: ${mark.part}`}
                      data-testid={`select-damage-severity-${pendingIndex}`}
                    >
                      {severityOptions.map((option) => (
                        <option key={option.value} value={option.value}>{option.label}</option>
                      ))}
                    </select>
                    <input
                      className="field !min-h-9 text-xs"
                      value={mark.description}
                      onChange={(event) => onChange(pendingIndex, { ...mark, description: event.target.value })}
                      placeholder="Описание дефекта"
                      aria-label={`Описание дефекта: ${mark.part}`}
                      data-testid={`input-damage-description-${pendingIndex}`}
                    />
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
