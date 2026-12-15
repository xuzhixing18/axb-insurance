import { CheckCircleOutlined, RightOutlined, TeamOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';

import { formatCategoryLabel } from './categoryLabels';
import type { Product } from './types';

interface ProductCardProps {
  product: Product;
  onView: (product: Product) => void;
}

export function ProductCard({ product, onView }: ProductCardProps) {
  const [imageFailed, setImageFailed] = useState(false);

  return (
    <article className="product-card">
      <div className="product-card__main">
        <div className="product-card__media">
          {!imageFailed && product.image_url ? (
            <img
              src={product.image_url}
              alt=""
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setImageFailed(true)}
            />
          ) : (
            <span>{formatCategoryLabel(product.category)}</span>
          )}
          <strong>{formatCategoryLabel(product.category)}</strong>
        </div>
        <div className="product-card__summary">
          <h3 title={product.name}>{product.name}</h3>
          <p className="product-card__insurer">{product.insurer}</p>
          {product.description ? (
            <p className="product-card__description">{product.description}</p>
          ) : null}
        </div>
      </div>
      <div className="product-card__audience">
        <TeamOutlined />
        <span>适合人群：{product.target_group ?? '详见条款'}</span>
      </div>
      <ul className="product-card__highlights">
        {product.highlights.slice(0, 3).map((highlight) => (
          <li key={highlight}>
            <CheckCircleOutlined />
            <span>{highlight}</span>
          </li>
        ))}
      </ul>
      <div className="product-card__footer">
        <div>
          <span>年缴保费参考</span>
          {product.min_premium !== null ? (
            <>
              <strong>¥{product.min_premium.toLocaleString('zh-CN')}</strong>
              <small>起</small>
            </>
          ) : (
            <strong>以实际试算为准</strong>
          )}
        </div>
        <Button type="link" onClick={() => onView(product)}>
          查看详情 <RightOutlined />
        </Button>
      </div>
    </article>
  );
}
