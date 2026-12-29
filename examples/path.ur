// Shortest walking distance in a grid, one obstacle cell, four directions.
fn main(){
    let side = arg(0,10)
    let wall = arg(1,14)
    if side < 1 or side > 2048 {
        warn("Choose a side from 1 to 2048")
        status_code(1)
    } else {
        let cells = side*side
        var dist = array int(cells)
        var pending = queue_new()
        if wall != 0 { dist[0]=1; enqueue(edit pending,0) }
        while queue_size(pending)>0 {
            let next=dequeue(edit pending)
            let u=or_int(next,0)
            for k in 0..4 {
                var v=u
                if k==0 and u>=side { v=u-side }
                if k==1 and u+side<cells { v=u+side }
                if k==2 and u%side>0 { v=u-1 }
                if k==3 and u%side<side-1 { v=u+1 }
                if v!=wall and dist[v]==0 {
                    dist[v]=dist[u]+1
                    enqueue(edit pending,v)
                }
            }
        }
        print(dist[cells-1]-1)
    }
}
