package main

// The installer's screens (Bubble Tea): a welcome, one question a screen,
// a summary, the progress of each step with its own bar and the overall
// one, and the end.

import (
	"context"
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"

	"charm.land/bubbles/v2/progress"
	"charm.land/bubbles/v2/spinner"
	tea "charm.land/bubbletea/v2"
	"charm.land/lipgloss/v2"
)

// ── look ────────────────────────────────────────────────────────────

var (
	pink, accent, green, yellow, red, dim, barA, barB, barC string

	sTitle, sHead, sDim, sOk, sWarn, sErr, sAccent, sButton, sChosen, sFrame, sKeyHelp lipgloss.Style
)

// initStyles: Adwaita's colours, the light or the dark ones as the
// terminal's background is (main asks it before the screens start).
func initStyles(dark bool) {
	ld := func(light, darkc string) string {
		if dark {
			return darkc
		}
		return light
	}
	pink = ld("#c2185b", "#f48fb1")
	accent = ld("#1c71d8", "#78aeed") // Adwaita blue
	green = ld("#26a269", "#8ff0a4")
	yellow = ld("#9c6e03", "#f8e45c")
	red = ld("#c01c28", "#f66151")
	dim = ld("#77767b", "#9a9996")
	barA, barB, barC = ld("#1c71d8", "#78aeed"), ld("#9141ac", "#c061cb"), ld("#c2185b", "#f48fb1")
	c := lipgloss.Color
	sTitle = lipgloss.NewStyle().Bold(true).Foreground(c(pink))
	sHead = lipgloss.NewStyle().Bold(true)
	sDim = lipgloss.NewStyle().Foreground(c(dim))
	sOk = lipgloss.NewStyle().Foreground(c(green))
	sWarn = lipgloss.NewStyle().Foreground(c(yellow))
	sErr = lipgloss.NewStyle().Foreground(c(red)).Bold(true)
	sAccent = lipgloss.NewStyle().Foreground(c(accent))
	sButton = lipgloss.NewStyle().Padding(0, 2).Border(lipgloss.RoundedBorder()).BorderForeground(c(dim))
	sChosen = sButton.BorderForeground(c(accent)).Foreground(c(accent)).Bold(true)
	sFrame = lipgloss.NewStyle().Padding(1, 2)
	sKeyHelp = lipgloss.NewStyle().Foreground(c(dim))
}

// ── messages from the steps (they run in their own goroutine) ──────

type (
	msgStepStart struct{ i int }
	msgProgress  struct{ f float64 }
	msgDetail    struct{ s string }
	msgOk        struct{ s string }
	msgWarn      struct{ s string }
	msgStepEnd   struct{ i int }
	msgAllDone   struct{ err error }
	msgSudo      struct{ err error }
	msgTick      struct{}
)

// tuiReporter sends what a step says to the screen.
type tuiReporter struct {
	p   *tea.Program
	log *Log
}

func (t tuiReporter) Progress(f float64) { t.p.Send(msgProgress{f}) }
func (t tuiReporter) Detail(s string)    { t.p.Send(msgDetail{s}) }
func (t tuiReporter) Ok(s string)        { t.p.Send(msgOk{s}) }

// (in the log too: the screen is gone once it is done)
func (t tuiReporter) Warn(s string) {
	t.log.Println("warning: " + s)
	t.p.Send(msgWarn{s})
}

// ── the model ───────────────────────────────────────────────────────

type screen int

const (
	scWelcome screen = iota
	scUnsupported
	scQuestion
	scSummary
	scSudo
	scRunning
	scDone
)

type stepState struct {
	title  string
	state  string // wait, run, ok, warn, fail
	notes  []note
	frac   float64
	detail string
}

type note struct {
	warn bool
	s    string
}

type model struct {
	x   *Install
	qs  []Question
	q   int   // the question on screen
	sel []int // each question's highlighted option
	// a question that takes several: which of its options are chosen
	chk [][]bool
	sc  screen
	// a question that takes several was confirmed with none chosen
	none bool
	// Uninstall Flamingo Plasma and Lite was chosen on the first screen (main.go does it)
	uninstall bool
	steps     []Step
	st        []stepState
	cur       int
	bar       progress.Model
	overall   progress.Model
	spin      spinner.Model
	width     int
	height    int
	warns     []string
	err       error
	stop      context.CancelFunc
	asking    bool // "stop the installation?"
	quit      bool
	pulse     int
	started   time.Time
	prog      *tea.Program
}

func newModel(x *Install, qs []Question) *model {
	m := &model{x: x, qs: qs, width: 80, height: 24}
	m.sel = make([]int, len(qs))
	m.chk = make([][]bool, len(qs))
	for i, q := range qs {
		m.sel[i] = q.Def
		if q.Multi {
			m.chk[i] = make([]bool, len(q.Opts))
			for _, k := range q.DefSet {
				m.chk[i][k] = true
			}
		}
	}
	m.makeBars(48)
	switch {
	case x.Mode != "menu":
		m.sc = scRunning // --defaults, --update: straight to the work
	default:
		m.sc = scWelcome
	}
	return m
}

// the bars and the spinner, in the colours of the moment
func (m *model) makeBars(w int) {
	bar := func(a, b string) progress.Model {
		return progress.New(progress.WithColors(lipgloss.Color(a), lipgloss.Color(b)), progress.WithoutPercentage(),
			progress.WithWidth(w), progress.WithFillCharacters('█', '░'))
	}
	m.bar, m.overall = bar(barA, barB), bar(barC, barB)
	m.spin = spinner.New(spinner.WithSpinner(spinner.MiniDot), spinner.WithStyle(sAccent))
}

func (m *model) Init() tea.Cmd {
	// the terminal's background, to pick Adwaita's light or dark colours:
	// the answer comes as a message, and keys typed meanwhile are not lost
	if m.sc == scRunning {
		return tea.Batch(tea.RequestBackgroundColor, m.begin())
	}
	return tea.RequestBackgroundColor
}

func tick() tea.Cmd {
	return tea.Tick(90*time.Millisecond, func(time.Time) tea.Msg { return msgTick{} })
}

func (m *model) choices() Choices {
	c := Choices{}
	for i, q := range m.qs {
		if q.Multi {
			var keys []string
			for k, o := range q.Opts {
				if m.chk[i][k] {
					keys = append(keys, o.Key)
				}
			}
			c[q.Key] = strings.Join(keys, ",")
			continue
		}
		c[q.Key] = q.Opts[m.sel[i]].Key
	}
	return c
}

// begin: sudo first (on the plain terminal, so its own prompt works), then the steps.
func (m *model) begin() tea.Cmd {
	if m.x.Mode == "menu" {
		m.x.C = m.choices()
	}
	m.steps = m.x.Steps()
	m.st = make([]stepState, len(m.steps))
	for i, s := range m.steps {
		m.st[i] = stepState{title: s.Title, state: "wait", frac: -1}
	}
	if m.x.NeedsSudo() && exec.Command("sudo", "-n", "true").Run() != nil {
		m.sc = scSudo
		c := exec.Command("sh", "-c", `printf '\n  Flamingo needs your password for packages and system files (sudo).\n\n'; sudo -v`)
		return tea.ExecProcess(c, func(err error) tea.Msg { return msgSudo{err} })
	}
	return m.run()
}

func (m *model) run() tea.Cmd {
	m.sc = scRunning
	m.started = time.Now()
	ctx, cancel := context.WithCancel(context.Background())
	m.stop = cancel
	if m.x.Sys.Family != "" {
		sudoKeepAlive(ctx)
	}
	p := m.prog
	go func() {
		r := tuiReporter{p, m.x.Log}
		var err error
		for i, s := range m.steps {
			p.Send(msgStepStart{i})
			m.x.Log.Printf("== %s", s.Title)
			err = s.Run(ctx, m.x, r)
			p.Send(msgStepEnd{i})
			if ctx.Err() != nil {
				err = fatal("stopped")
				break
			}
			if _, ok := err.(errFatal); ok {
				break
			}
			if err != nil {
				r.Warn(err.Error())
				err = nil
			}
		}
		p.Send(msgAllDone{err})
	}()
	return tea.Batch(m.spin.Tick, tick())
}

var debug = os.Getenv("FLAMINGO_DEBUG") != ""

func (m *model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	if debug {
		if _, ok := msg.(msgTick); !ok {
			if _, ok := msg.(spinner.TickMsg); !ok {
				m.x.Log.Printf("msg %T %v", msg, msg)
			}
		}
	}
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width, m.height = msg.Width, msg.Height
		w := min(56, msg.Width-14)
		if w < 10 {
			w = 10
		}
		m.bar.SetWidth(w)
		m.overall.SetWidth(w)
		return m, nil
	case tea.KeyPressMsg:
		return m.key(msg)
	case tea.BackgroundColorMsg:
		initStyles(msg.IsDark())
		m.makeBars(m.bar.Width())
		if m.sc == scRunning {
			return m, m.spin.Tick
		}
		return m, nil
	case msgSudo:
		if msg.err != nil {
			m.err = fatal("sudo is needed for packages and system files")
			m.sc = scDone
			return m, nil
		}
		return m, m.run()
	case msgStepStart:
		m.cur = msg.i
		m.st[msg.i].state = "run"
		m.st[msg.i].frac = -1
		return m, nil
	case msgProgress:
		if m.sc == scRunning && m.cur < len(m.st) {
			m.st[m.cur].frac = msg.f
		}
		return m, nil
	case msgDetail:
		if m.cur < len(m.st) {
			m.st[m.cur].detail = msg.s
		}
		return m, nil
	case msgOk:
		if m.cur < len(m.st) {
			m.st[m.cur].notes = append(m.st[m.cur].notes, note{false, msg.s})
		}
		return m, nil
	case msgWarn:
		if m.cur < len(m.st) {
			m.st[m.cur].notes = append(m.st[m.cur].notes, note{true, msg.s})
		}
		m.warns = append(m.warns, msg.s)
		return m, nil
	case msgStepEnd:
		s := &m.st[msg.i]
		s.state = "ok"
		for _, n := range s.notes {
			if n.warn {
				s.state = "warn"
			}
		}
		s.frac, s.detail = 1, ""
		return m, nil
	case msgAllDone:
		m.err = msg.err
		if m.err != nil && m.cur < len(m.st) {
			m.st[m.cur].state = "fail"
		}
		m.sc = scDone
		m.asking = false
		if m.stop != nil {
			m.stop()
		}
		if m.x.Mode != "menu" { // --defaults, --update: nobody to press Enter; the summary is printed after
			return m, tea.Quit
		}
		return m, nil
	case msgTick:
		m.pulse++
		if m.sc == scRunning {
			return m, tick()
		}
		return m, nil
	case spinner.TickMsg:
		var c tea.Cmd
		m.spin, c = m.spin.Update(msg)
		return m, c
	}
	return m, nil
}

func (m *model) key(k tea.KeyPressMsg) (tea.Model, tea.Cmd) {
	s := k.String()
	if debug {
		m.x.Log.Printf("key %q on screen %d", s, m.sc)
	}
	if s == "space" {
		s = " "
	}
	if m.sc == scRunning || m.sc == scSudo {
		if m.asking {
			switch s {
			case "y", "Y", "enter", "ctrl+c":
				m.stop()
				m.asking = false
			default:
				m.asking = false
			}
			return m, nil
		}
		if s == "ctrl+c" || s == "q" {
			m.asking = true
		}
		return m, nil
	}
	if s == "ctrl+c" {
		m.quit = true
		return m, tea.Quit
	}
	switch m.sc {
	case scWelcome:
		switch s {
		case "enter", " ":
			if m.x.Sys.Family == "" || !m.x.Sys.HasSystemd {
				m.sc = scUnsupported
				m.sel = append(m.sel, 1) // its own yes/no, "No" first
			} else {
				m.sc = scQuestion
			}
		case "u":
			if liteInstalled(m.x) || plasmaInstalled(m.x) {
				m.uninstall = true
				m.quit = true
				return m, tea.Quit
			}
		case "q", "esc":
			m.quit = true
			return m, tea.Quit
		}
	case scUnsupported:
		i := len(m.sel) - 1
		switch s {
		case "left", "h", "right", "l", "tab":
			m.sel[i] = 1 - m.sel[i]
		case "y":
			m.sel[i] = 0
			m.sel = m.sel[:i]
			m.sc = scQuestion
		case "n", "q":
			m.quit = true
			return m, tea.Quit
		case "enter":
			if m.sel[i] == 0 {
				m.sel = m.sel[:i]
				m.sc = scQuestion
			} else {
				m.quit = true
				return m, tea.Quit
			}
		case "esc":
			m.sel = m.sel[:i]
			m.sc = scWelcome
		}
	case scQuestion:
		q := m.qs[m.q]
		n := len(q.Opts)
		vertical := n > 2
		if q.Multi {
			// check boxes: the arrows move, space or a number ticks, enter goes on
			m.none = false
			switch s {
			case "up", "k":
				m.sel[m.q] = (m.sel[m.q] + n - 1) % n
			case "down", "j", "tab":
				m.sel[m.q] = (m.sel[m.q] + 1) % n
			case " ", "space", "x":
				m.chk[m.q][m.sel[m.q]] = !m.chk[m.q][m.sel[m.q]]
			case "1", "2", "3", "4":
				if i := int(s[0] - '1'); i < n {
					m.sel[m.q] = i
					m.chk[m.q][i] = !m.chk[m.q][i]
				}
			case "enter":
				any := false
				for _, on := range m.chk[m.q] {
					any = any || on
				}
				if any {
					m.next()
				} else {
					m.none = true
				}
			case "esc", "backspace", "b":
				if m.q > 0 {
					m.q--
				} else {
					m.sc = scWelcome
				}
			case "q":
				m.quit = true
				return m, tea.Quit
			}
			return m, nil
		}
		switch s {
		case "left", "h":
			if !vertical {
				m.sel[m.q] = (m.sel[m.q] + n - 1) % n
			}
		case "right", "l", "tab":
			if !vertical {
				m.sel[m.q] = (m.sel[m.q] + 1) % n
			} else if s == "tab" {
				m.sel[m.q] = (m.sel[m.q] + 1) % n
			}
		case "up", "k":
			if vertical {
				m.sel[m.q] = (m.sel[m.q] + n - 1) % n
			}
		case "down", "j":
			if vertical {
				m.sel[m.q] = (m.sel[m.q] + 1) % n
			}
		case "y":
			if !vertical {
				m.sel[m.q] = 0
				m.next()
			}
		case "n":
			if !vertical {
				m.sel[m.q] = 1
				m.next()
			}
		case "1", "2", "3", "4":
			if i := int(s[0] - '1'); i < n {
				m.sel[m.q] = i
				m.next()
			}
		case "enter", " ":
			m.next()
		case "esc", "backspace", "b":
			if m.q > 0 {
				m.q--
			} else {
				m.sc = scWelcome
			}
		case "q":
			m.quit = true
			return m, tea.Quit
		}
	case scSummary:
		switch s {
		case "enter", "i":
			return m, m.begin()
		case "esc", "backspace", "b":
			m.sc = scQuestion
			m.q = len(m.qs) - 1
		case "q":
			m.quit = true
			return m, tea.Quit
		}
	case scDone:
		switch s {
		case "enter", "q", "esc", " ":
			return m, tea.Quit
		}
	}
	return m, nil
}

func (m *model) next() {
	if m.q < len(m.qs)-1 {
		m.q++
	} else {
		m.sc = scSummary
	}
}

// ── views ───────────────────────────────────────────────────────────

func (m *model) header(right string) string {
	title := sTitle.Render("Flamingo") + sDim.Render(" installer")
	gap := m.width - 4 - lipgloss.Width(title) - lipgloss.Width(right)
	if gap < 2 {
		gap = 2
	}
	return title + strings.Repeat(" ", gap) + sDim.Render(right)
}

func (m *model) wrap(s string) string {
	w := min(72, m.width-6)
	if w < 20 {
		w = 20
	}
	return lipgloss.NewStyle().Width(w).Render(s)
}

func (m *model) View() tea.View {
	v := tea.NewView(m.content())
	v.AltScreen = true
	v.WindowTitle = "Flamingo installer"
	return v
}

func (m *model) content() string {
	if m.quit {
		return ""
	}
	var b strings.Builder
	switch m.sc {
	case scWelcome:
		b.WriteString(m.header("") + "\n\n")
		b.WriteString(sHead.Render("GNOME's desktop and Settings, remade for pleamar-wm") + "\n\n")
		support := sOk.Render("supported")
		if m.x.Sys.Family == "" {
			support = sErr.Render("not supported") + sDim.Render(": no pacman, dnf, zypper or apt")
		}
		if !m.x.Sys.HasSystemd {
			support += sWarn.Render(" · no systemd")
		}
		b.WriteString(fmt.Sprintf("%s  %s (%s)\n", sDim.Render("Distribution"), m.x.Sys.Distro, support))
		b.WriteString(fmt.Sprintf("%s     %s\n", sDim.Render("Flamingo"), tilde(m.x.Dest)))
		b.WriteString(fmt.Sprintf("%s          %s\n\n", sDim.Render("Log"), tilde(m.x.Log.Path)))
		b.WriteString(m.wrap("This installs pleamar, the Flamingo you choose next (Flamingo Plasma, Flamingo Desktop, Flamingo Lite: any of them, together; pleamar-wm with Flamingo Desktop), and the extras, one question at a time. Nothing is changed until you confirm at the end. It asks for your password (sudo) for packages and system files.") + "\n\n")
		b.WriteString(sChosen.Render("Start") + "\n\n")
		if liteInstalled(m.x) || plasmaInstalled(m.x) {
			what := "Flamingo Lite"
			switch {
			case liteInstalled(m.x) && plasmaInstalled(m.x):
				what = "Flamingo Plasma and Lite (Plasma's own shell back)"
			case plasmaInstalled(m.x):
				what = "Flamingo Plasma (Plasma's own shell back)"
			}
			b.WriteString(sKeyHelp.Render("enter start · u uninstall " + what + " · q quit"))
		} else {
			b.WriteString(sKeyHelp.Render("enter start · q quit"))
		}
	case scUnsupported:
		b.WriteString(m.header("") + "\n\n")
		b.WriteString(sWarn.Render("Continue anyway?") + "\n\n")
		var why string
		if m.x.Sys.Family == "" {
			why = "This installer knows pacman, dnf, zypper and apt; " + m.x.Sys.Distro + " has none of them, so the package steps would only list what to install."
		} else {
			why = "Flamingo needs systemd (logind, timedatectl, localectl, hostnamectl), which this system is not running. Parts of the shell and Settings will not work."
		}
		b.WriteString(m.wrap(why) + "\n\n")
		b.WriteString(m.buttons(yesNo, m.sel[len(m.sel)-1]) + "\n\n")
		b.WriteString(sKeyHelp.Render("←/→ choose · enter confirm · esc back"))
	case scQuestion:
		q := m.qs[m.q]
		b.WriteString(m.header(fmt.Sprintf("question %d of %d", m.q+1, len(m.qs))) + "\n")
		b.WriteString(m.dots() + "\n\n")
		b.WriteString(sHead.Render(q.Title) + "\n\n")
		b.WriteString(m.wrap(q.Body) + "\n\n")
		if q.Multi {
			for i, o := range q.Opts {
				box, st := "[ ]", lipgloss.NewStyle()
				if m.chk[m.q][i] {
					box = "[✓]"
				}
				point := " "
				if i == m.sel[m.q] {
					point, st = "›", sAccent.Bold(true)
				}
				line := st.Render(fmt.Sprintf(" %s %s %s", point, box, o.Label))
				if o.Hint != "" {
					line += sDim.Render("  " + o.Hint)
				}
				b.WriteString(line + "\n")
			}
			if m.none {
				b.WriteString("\n" + sWarn.Render("Choose at least one.") + "\n")
			}
			b.WriteString("\n" + sKeyHelp.Render("↑/↓ move · space choose (several can be) · enter next · esc back · q quit"))
		} else if len(q.Opts) > 2 {
			for i, o := range q.Opts {
				mark, st := "○", lipgloss.NewStyle()
				if i == m.sel[m.q] {
					mark, st = "●", sAccent.Bold(true)
				}
				line := st.Render(fmt.Sprintf("  %s %s", mark, o.Label))
				if o.Hint != "" {
					line += sDim.Render("  " + o.Hint)
				}
				if i == q.Def {
					line += sDim.Render("  (default)")
				}
				b.WriteString(line + "\n")
			}
			b.WriteString("\n" + sKeyHelp.Render("↑/↓ choose · enter next · esc back · q quit"))
		} else {
			b.WriteString(m.buttons(q.Opts, m.sel[m.q]) + "\n\n")
			b.WriteString(sKeyHelp.Render("←/→ or y/n choose · enter next · esc back · q quit"))
		}
	case scSummary:
		b.WriteString(m.header("ready") + "\n")
		b.WriteString(m.dots() + "\n\n")
		b.WriteString(sHead.Render("Ready to install") + "\n\n")
		for i, q := range m.qs {
			if q.Multi {
				var labels []string
				for k, o := range q.Opts {
					if m.chk[i][k] {
						labels = append(labels, o.Label)
					}
				}
				b.WriteString(fmt.Sprintf("  %-44s %s\n", strings.TrimSuffix(q.Title, "?"), sAccent.Render(strings.Join(labels, ", "))))
				continue
			}
			o := q.Opts[m.sel[i]]
			val := o.Label
			switch o.Key {
			case "yes":
				val = sOk.Render("✓ yes")
			case "no":
				val = sDim.Render("– no")
			default:
				val = sAccent.Render(val)
			}
			b.WriteString(fmt.Sprintf("  %-44s %s\n", strings.TrimSuffix(q.Title, "?"), val))
		}
		b.WriteString("\n" + m.wrap(sDim.Render("Flamingo goes in "+tilde(m.x.Dest)+". Backups of what it changes end in .before-flamingo.")) + "\n\n")
		b.WriteString(sChosen.Render("Install") + "\n\n")
		b.WriteString(sKeyHelp.Render("enter install · esc change answers · q quit"))
	case scSudo:
		b.WriteString(m.header("") + "\n\n" + sDim.Render("waiting for sudo…"))
	case scRunning, scDone:
		b.WriteString(m.runView())
	}
	return sFrame.Render(b.String()) + "\n"
}

// the questions as a row of dots: done, current, to come
func (m *model) dots() string {
	var d []string
	for i := range m.qs {
		switch {
		case m.sc == scSummary || i < m.q:
			d = append(d, sAccent.Render("●"))
		case i == m.q:
			d = append(d, sTitle.Render("◉"))
		default:
			d = append(d, sDim.Render("○"))
		}
	}
	return strings.Join(d, " ")
}

func (m *model) buttons(opts []Option, sel int) string {
	var bs []string
	for i, o := range opts {
		if i == sel {
			bs = append(bs, sChosen.Render(o.Label))
		} else {
			bs = append(bs, sButton.Render(o.Label))
		}
	}
	return lipgloss.JoinHorizontal(lipgloss.Top, intersperse(bs, "  ")...)
}

func intersperse(xs []string, sep string) []string {
	var out []string
	for i, x := range xs {
		if i > 0 {
			out = append(out, sep)
		}
		out = append(out, x)
	}
	return out
}

// a bar that cannot know how far along it is: a light that goes to and fro
func (m *model) pulseBar(w int) string {
	seg := w / 5
	if seg < 3 {
		seg = 3
	}
	span := w - seg
	pos := m.pulse % (2 * span)
	if pos > span {
		pos = 2*span - pos
	}
	return sDim.Render(strings.Repeat("░", pos)) +
		sAccent.Render(strings.Repeat("█", seg)) +
		sDim.Render(strings.Repeat("░", w-seg-pos))
}

func (m *model) runView() string {
	var b strings.Builder
	right := ""
	if !m.started.IsZero() {
		right = elapsed(time.Since(m.started))
	}
	if m.sc == scDone {
		right = ""
	}
	b.WriteString(m.header(right) + "\n\n")
	done := 0
	for _, s := range m.st {
		var icon string
		switch s.state {
		case "wait":
			icon = sDim.Render("○")
		case "run":
			icon = m.spin.View()
		case "ok":
			icon = sOk.Render("✓")
			done++
		case "warn":
			icon = sWarn.Render("!")
			done++
		case "fail":
			icon = sErr.Render("✗")
		}
		title := s.title
		switch s.state {
		case "run":
			title = sHead.Render(title)
		case "wait":
			title = sDim.Render(title)
		}
		b.WriteString(fmt.Sprintf("%s %s\n", icon, title))
		if s.state == "run" {
			if s.frac < 0 {
				b.WriteString("  " + m.pulseBar(m.bar.Width()) + "\n")
			} else {
				b.WriteString("  " + m.bar.ViewAs(s.frac) + sDim.Render(fmt.Sprintf(" %3.0f%%", s.frac*100)) + "\n")
			}
			if s.detail != "" {
				b.WriteString("  " + sDim.Render(clip(s.detail, m.width-8)) + "\n")
			}
		}
		// what a step said: its warnings always, its results while it runs
		// (the last three; the log keeps them all)
		var oks []string
		for _, n := range s.notes {
			if n.warn {
				b.WriteString("  " + sWarn.Render("! "+clip(n.s, m.width-10)) + "\n")
			} else if s.state == "run" {
				oks = append(oks, n.s)
			}
		}
		if len(oks) > 3 {
			oks = oks[len(oks)-3:]
		}
		for _, o := range oks {
			b.WriteString("  " + sDim.Render("✓ "+clip(o, m.width-10)) + "\n")
		}
	}
	// overall: the steps done, and the share of the one running
	total := float64(len(m.st))
	f := float64(done)
	if m.sc == scRunning && m.cur < len(m.st) && m.st[m.cur].state == "run" && m.st[m.cur].frac > 0 {
		f += m.st[m.cur].frac
	}
	if total > 0 {
		b.WriteString("\n" + sDim.Render("Overall ") + m.overall.ViewAs(f/total) +
			sDim.Render(fmt.Sprintf(" %d of %d", done, len(m.st))) + "\n")
	}
	switch {
	case m.asking:
		b.WriteString("\n" + sWarn.Render("Stop the installation? y stops · any other key goes on") + "\n")
	case m.sc == scRunning:
		b.WriteString("\n" + sKeyHelp.Render("log: "+tilde(m.x.Log.Path)+" · ctrl+c stops") + "\n")
	case m.sc == scDone:
		b.WriteString("\n" + m.doneView())
	}
	return b.String()
}

func (m *model) doneView() string {
	var b strings.Builder
	if m.err != nil {
		b.WriteString(sErr.Render("The installation stopped: "+m.err.Error()) + "\n\n")
		b.WriteString(m.wrap("What was done stays done; run the installer again to go on. The log says what went wrong: "+tilde(m.x.Log.Path)) + "\n\n")
		b.WriteString(sKeyHelp.Render("enter quit"))
		return b.String()
	}
	if m.x.Mode == "update" {
		b.WriteString(sOk.Render("Updated.") + "\n")
		return b.String()
	}
	b.WriteString(sOk.Bold(true).Render("Flamingo is installed.") + "\n\n")
	b.WriteString(m.wrap(loginHint(m.x)) + "\n\n")
	b.WriteString(fmt.Sprintf("  %s  %s\n", sDim.Render("Update later "), "flamingo update"))
	b.WriteString(fmt.Sprintf("  %s  %s\n", sDim.Render("Settings     "), "flamingo settings"))
	b.WriteString(fmt.Sprintf("  %s  %s\n", sDim.Render("Requirements "), tilde(m.x.Src)+"/docs/deploy.md"))
	if len(m.warns) > 0 {
		b.WriteString("\n" + sWarn.Render(fmt.Sprintf("%d warning(s), above; details in %s", len(m.warns), tilde(m.x.Log.Path))) + "\n")
	}
	b.WriteString("\n" + sKeyHelp.Render("enter quit"))
	return b.String()
}

func clip(s string, w int) string {
	if w < 10 {
		w = 10
	}
	r := []rune(s)
	if len(r) > w {
		return string(r[:w-1]) + "…"
	}
	return s
}

func elapsed(d time.Duration) string {
	d = d.Round(time.Second)
	return fmt.Sprintf("%d:%02d", int(d.Minutes()), int(d.Seconds())%60)
}
