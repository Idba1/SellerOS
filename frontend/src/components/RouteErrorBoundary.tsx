import { Component, type ErrorInfo, type ReactNode } from 'react'
import { Card } from '../ui/primitives'

type Props = { children: ReactNode }
type State = { failed: boolean }

export class RouteErrorBoundary extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    if (import.meta.env.DEV) console.error('SellerOS route rendering failed', error, info)
  }

  retry = () => {
    this.setState({ failed: false })
  }

  render() {
    if (!this.state.failed) return this.props.children
    return <Card className="products-state" role="alert"><span className="products-state-mark" aria-hidden="true">□</span><h2>This workspace view could not be displayed</h2><p>The rest of SellerOS is still available. Retry this view or return to the dashboard.</p><div><button className="button" type="button" onClick={this.retry}>Retry view</button> <a className="button button-secondary" href="/">Dashboard</a></div></Card>
  }
}
